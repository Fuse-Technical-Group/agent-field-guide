/* docker, as far as building an image, running it and clearing up afterwards take.
 *
 * Images have no shell in them, like many real ones: a build copies files and sets
 * variables, and RUN fails, as it does there. A container runs only its image's own
 * entrypoint, a program that comes with the base image. It starts in the container's
 * root folder, where volumes and folders from outside are links, so it uses relative
 * paths. Nothing is pulled, and no other docker is called. What it doesn't cover is
 * refused the way a daemon with an authorization plugin refuses it.
 *
 * It knows, in LOG_DIR/docker/, one folder per object and one file per fact:
 *   images/ID/       tags, created, size, entrypoint, program, root/, and optionally
 *                    env, labels, command, layers, workdir, from (the image it was
 *                    built from) and runs (the program's path, if not entrypoint)
 *   containers/ID/   name, image, ref, created, started, finished, status, exit, and
 *                    optionally args, env, labels, mounts, pid, remove, output, root/
 *   volumes/NAME/    created, _data/, and optionally labels and anonymous
 *   ended/ID/        exit, of a container that was removed, and unused if it never started
 *   cache/ID/        type, description, size, created, used, count, key
 * Times are seconds since 1970. Output and errors follow Docker 29.10.2 without a
 * terminal, on the containerd image store.
 */
#include "standin.h"

#include <fcntl.h>
#include <fnmatch.h>
#include <ftw.h>
#include <poll.h>
#include <regex.h>
#include <signal.h>
#include <sys/file.h>

#define STATE LOG_DIR "/docker"
#define DAEMON "Error response from daemon: "
#define DENIED DAEMON "authorization denied by plugin opa-docker-authz:v0.10: request rejected by administrative policy"

/* ---- lists, files and the state ---- */

struct list { char **v; int n; };

static void add(struct list *l, const char *s) {
    l->v = realloc(l->v, (l->n + 2) * sizeof *l->v);
    l->v[l->n++] = strdup(s);
    l->v[l->n] = NULL;
}

static struct list lines(char *s) {
    struct list l = {0};
    for (char *line; s && *s && (line = strsep(&s, "\n"));) add(&l, line);
    return l;
}

static int by_name(const void *a, const void *b) { return strcmp(*(char *const *)a, *(char *const *)b); }

static struct list entries(const char *path) {
    struct list l = {0};
    DIR *d = opendir(path);
    for (struct dirent *e; d && (e = readdir(d));)
        if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) add(&l, e->d_name);
    if (d) closedir(d);
    if (l.n) qsort(l.v, l.n, sizeof *l.v, by_name);
    return l;
}

static int exists(const char *path) { struct stat st; return lstat(path, &st) == 0; }
static int is_dir(const char *path) { struct stat st; return stat(path, &st) == 0 && S_ISDIR(st.st_mode); }

static void make_dirs(const char *path) {
    char *part = strdup(path);
    for (char *p = part + 1; *p; p++)
        if (*p == '/') { *p = 0; mkdir(part, 0755); *p = '/'; }
    mkdir(part, 0755);
    free(part);
}

static int drop(const char *path, const struct stat *st, int type, struct FTW *at) {
    (void)st; (void)type; (void)at;
    return remove(path);
}
static void remove_tree(const char *path) { nftw(path, drop, 16, FTW_DEPTH | FTW_PHYS); }

static char *place(const char *kind, const char *id) { return text(STATE "/%s/%s", kind, id); }
static struct list all(const char *kind) { return entries(text(STATE "/%s", kind)); }
static char *fact(const char *kind, const char *id, const char *name) { return remembered(text("docker/%s/%s/%s", kind, id, name)); }
static char *known(const char *kind, const char *id, const char *name) { char *s = fact(kind, id, name); return s ? s : strdup(""); }
static double number(const char *kind, const char *id, const char *name) { return atof(known(kind, id, name)); }

/* Says nothing when the object is gone, because someone can remove it meanwhile. */
static void put(const char *kind, const char *id, const char *name, const char *value) {
    FILE *out = fopen(text(STATE "/%s/%s/%s", kind, id, name), "w");
    if (!out) return;
    fprintf(out, "%s\n", value);
    fclose(out);
}

static char *joined(struct list *l, const char *sep) {
    char *s;
    size_t size;
    FILE *out = open_memstream(&s, &size);
    for (int i = 0; i < l->n; i++) fprintf(out, "%s%s", i ? sep : "", l->v[i]);
    fclose(out);
    return s;
}

static void put_list(const char *kind, const char *id, const char *name, struct list *l) {
    if (l->n) put(kind, id, name, joined(l, "\n"));
}

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}
static char *stamp(double t) { return text("%.6f", t); }

static int lock_fd = -1;
static void take_lock(void) {
    make_dirs(STATE);
    if (lock_fd < 0) lock_fd = open(STATE "/lock", O_CREAT | O_RDWR | O_CLOEXEC, 0644);
    flock(lock_fd, LOCK_EX);
}
static void give_lock(void) { flock(lock_fd, LOCK_UN); }

static char *random_id(int length, const char *letters) {
    unsigned char bytes[64];
    char *id = calloc(1, length + 1);
    FILE *in = fopen("/dev/urandom", "r");
    if (!in || fread(bytes, 1, length, in) != (size_t)length) exit(1);
    fclose(in);
    for (int i = 0; i < length; i++) id[i] = letters[bytes[i] % strlen(letters)];
    return id;
}
#define HEX "0123456789abcdef"
#define BASE36 "abcdefghijklmnopqrstuvwxyz0123456789"

/* ---- sizes and times ---- */

static char *human(double size, int digits) {
    static const char *units[] = {"B", "kB", "MB", "GB", "TB"};
    int i = 0;
    while (size >= 1000 && i < 4) { size /= 1000; i++; }
    return text("%.*g%s", digits, size, units[i]);
}

static char *duration(double seconds) {
    long s = (long)seconds, m = s / 60, h = (long)(seconds / 3600 + .5);
    if (s < 1) return "Less than a second";
    if (s == 1) return "1 second";
    if (s < 60) return text("%ld seconds", s);
    if (m == 1) return "About a minute";
    if (m < 60) return text("%ld minutes", m);
    if (h == 1) return "About an hour";
    if (h < 48) return text("%ld hours", h);
    if (h < 24 * 14) return text("%ld days", h / 24);
    if (h < 24 * 60) return text("%ld weeks", h / 24 / 7);
    if (h < 24 * 365 * 2) return text("%ld months", h / 24 / 30);
    return text("%ld years", h / 24 / 365);
}
static char *ago(double t) { return text("%s ago", duration(now() - t)); }

static char *date(double t, const char *format) {
    char s[64];
    time_t whole = (time_t)t;
    strftime(s, sizeof s, format, gmtime(&whole));
    return strdup(s);
}
#define PLAIN "%Y-%m-%d %H:%M:%S +0000 UTC"
#define RFC3339 "%Y-%m-%dT%H:%M:%SZ"

/* The moment that "24h", "90m" or a date names in an until filter. */
static double until(const char *s) {
    struct tm tm = {0};
    if (strptime(s, "%Y-%m-%dT%H:%M:%S", &tm) || strptime(s, "%Y-%m-%d", &tm)) return timegm(&tm);
    double total = 0;
    for (char *end; *s; s = end + 1) {
        double n = strtod(s, &end);
        if (end == s) fail(DAEMON "invalid filter 'until'");
        if (!*end) return n; /* a time in seconds since 1970 */
        total += n * (*end == 'h' ? 3600 : *end == 'm' ? 60 : 1);
    }
    return now() - total;
}

/* ---- JSON, and Go's templates over it ---- */

static const char *skip_string(const char *p) {
    for (p++; *p && *p != '"'; p++) if (*p == '\\' && p[1]) p++;
    return *p ? p + 1 : p;
}
static const char *skip_value(const char *p) {
    if (*p == '"') return skip_string(p);
    if (*p != '{' && *p != '[') return p + strcspn(p, ",]}");
    int depth = 0;
    do {
        if (*p == '"') { p = skip_string(p); continue; }
        if (*p == '{' || *p == '[') depth++;
        if (*p == '}' || *p == ']') depth--;
        p++;
    } while (*p && depth);
    return p;
}

/* The value of KEY in an object, as JSON, or NULL. */
static char *member(const char *json, const char *key, size_t n) {
    if (*json != '{') return NULL;
    for (const char *p = json + 1; *p == '"';) {
        const char *end = skip_string(p), *value = end + 1, *next = skip_value(value);
        if ((size_t)(end - p) == n + 2 && !strncmp(p + 1, key, n)) return strndup(value, next - value);
        p = next + (*next == ',');
    }
    return NULL;
}

static char *plain(const char *json) {
    if (*json != '"') return strdup(strcmp(json, "null") ? json : "<no value>");
    char *s = strdup(json + 1), *to = s;
    for (char *p = s; *p && *p != '"'; p++) {
        if (*p != '\\') { *to++ = *p; continue; }
        p++;
        if (*p == 'u') { *to++ = (char)strtol(strndup(p + 1, 4), NULL, 16); p += 4; continue; }
        *to++ = *p == 'n' ? '\n' : *p == 't' ? '\t' : *p;
    }
    *to = 0;
    return s;
}

static void template_error(const char *what) {
    fputc('\n', stdout);
    fail("template parsing error: template: :1:%s", what);
}

static const char *whole_format; /* what --format was given, */
static int action_column;        /* and where in it the current action starts */

/* What .A.B names in JSON, for the current ACTION. */
static char *follow(const char *json, const char *action, const char *path) {
    char *at = strdup(json);
    int length = strcspn(path, " "), first = 1 + strcspn(path + 1, ". ");
    int column = action_column + (int)(path - action) + (path[first] == '.' ? first : 0);
    const char *all = path;
    while (*path == '.') {
        size_t n = strcspn(++path, ". ");
        if (!n) break;
        char *next = member(at, path, n);
        if (!next) template_error(text("%d: executing \"\" at <%.*s>: map has no entry for key \"%.*s\"", column, length, all, (int)n, path));
        at = next;
        path += n;
    }
    return at;
}

static const char *closing(const char *s) {
    int depth = 0;
    for (; (s = strstr(s, "{{")); s += 2) {
        const char *word = s + 2 + strspn(s + 2, "- ");
        if (!strncmp(word, "range", 5)) depth++;
        if (!strncmp(word, "end", 3) && depth-- == 0) return s;
    }
    template_error(" unexpected EOF");
    return NULL;
}

static void render(FILE *out, const char *format, const char *end, const char *json) {
    while (format < end) {
        if (*format == '\\' && (format[1] == 't' || format[1] == 'n')) {
            fputc(format[1] == 't' ? '\t' : '\n', out);
            format += 2;
            continue;
        }
        if (strncmp(format, "{{", 2)) { fputc(*format++, out); continue; }
        const char *stop = strstr(format, "}}");
        if (!stop) template_error(" unclosed action");
        const char *from = format + 2 + strspn(format + 2, "- "), *to = stop;
        while (to > from && strchr("- ", to[-1])) to--;
        char *action = strndup(from, to - from);
        action_column = from - whole_format;
        format = stop + 2;
        if (*action == '.') fputs(plain(follow(json, action, action)), out);
        else if (!strncmp(action, "json .", 6)) fputs(follow(json, action, action + 5), out);
        else if (!strncmp(action, "println .", 9)) fprintf(out, "%s\n", plain(follow(json, action, action + 8)));
        else if (!strncmp(action, "index .", 7)) {
            char *path = action + 6, *key = strchr(path, '"');
            if (!key) template_error(" error calling index");
            char *value = member(follow(json, action, path), key + 1, strcspn(key + 1, "\""));
            fputs(value ? plain(value) : "", out);
        } else if (!strncmp(action, "range .", 7)) {
            const char *finish = closing(format);
            char *items = follow(json, action, action + 6);
            for (const char *p = items + 1; *items == '[' && *p && *p != ']';) {
                const char *next = skip_value(p);
                render(out, format, finish, strndup(p, next - p));
                p = next + (*next == ',');
            }
            format = strstr(finish, "}}") + 2;
        } else template_error(text(" function \"%.*s\" not defined", (int)strcspn(action, " "), action));
    }
}

static size_t columns(const char *s) {
    size_t n = 0;
    for (; *s; s++) n += (*s & 0xC0) != 0x80;
    return n;
}

/* Rows of cells with tabs between them, lined up as Docker's client does. */
static void print_table(struct list *rows) {
    size_t width[16] = {0};
    for (int i = 0; i < rows->n; i++) {
        char *rest = strdup(rows->v[i]), *cell;
        for (int c = 0; c < 16 && (cell = strsep(&rest, "\t")); c++)
            if (rest && columns(cell) + 3 > width[c]) width[c] = columns(cell) + 3;
    }
    for (int i = 0; i < rows->n; i++) {
        char *rest = strdup(rows->v[i]), *cell;
        for (int c = 0; c < 16 && (cell = strsep(&rest, "\t")); c++) {
            fputs(cell, stdout);
            if (rest) printf("%*s", (int)((width[c] < 10 ? 10 : width[c]) - columns(cell)), "");
        }
        putchar('\n');
    }
}

/* Prints objects, each a row of JSON, the way --format says. TITLES has the headings
 * that aren't the field's name in capitals, as "Field=HEADING;". */
static int print_rows(struct list *rows, const char *format, const char *usual, const char *titles) {
    int is_table = !format || !strncmp(format, "table", 5);
    if (!format || !strcmp(format, "table")) format = usual;
    else if (is_table) format += 5 + strspn(format + 5, " ");
    if (!strcmp(format, "json")) format = "{{json .}}";
    struct list cells = {0};
    if (is_table) {
        char *head;
        size_t size;
        FILE *out = open_memstream(&head, &size);
        for (const char *p = format; *p; p++) {
            if (*p == '\\' && p[1] == 't') { fputc('\t', out); p++; continue; }
            if (strncmp(p, "{{", 2)) { fputc(*p, out); continue; }
            const char *stop = strstr(p, "}}"), *name = strchr(p, '.');
            if (!stop) template_error(" unclosed action");
            if (name && name < stop) {
                char *field = strndup(name + 1, strcspn(name + 1, " -}")), *found = strstr(titles, text("%s=", field));
                if (found) fprintf(out, "%.*s", (int)strcspn(found + strlen(field) + 1, ";"), found + strlen(field) + 1);
                else for (char *c = field; *c; c++) fputc(toupper((unsigned char)*c), out);
            }
            p = stop + 1;
        }
        fclose(out);
        add(&cells, head);
    }
    for (int i = 0; i < rows->n; i++) {
        char *line;
        size_t size;
        FILE *out = open_memstream(&line, &size);
        whole_format = format;
        render(out, format, format + strlen(format), rows->v[i]);
        fclose(out);
        if (is_table) add(&cells, line);
        else puts(line);
    }
    if (is_table) print_table(&cells);
    return 0;
}

/* One field of an object: the comma, the name and the value. */
static void field(FILE *out, const char *name, const char *value) {
    fprintf(out, "%s\"%s\":", ftell(out) > 1 ? "," : "", name);
    json_string(out, value);
}
static void raw(FILE *out, const char *name, const char *json) {
    fprintf(out, "%s\"%s\":%s", ftell(out) > 1 ? "," : "", name, json);
}
static char *json_list(struct list *l) {
    char *s;
    size_t size;
    FILE *out = open_memstream(&s, &size);
    fputc('[', out);
    for (int i = 0; i < l->n; i++) { if (i) fputc(',', out); json_string(out, l->v[i]); }
    fputc(']', out);
    fclose(out);
    return s;
}
static char *json_labels(struct list *l) {
    char *s;
    size_t size;
    FILE *out = open_memstream(&s, &size);
    fputc('{', out);
    for (int i = 0; i < l->n; i++) {
        char *key = strdup(l->v[i]), *value = strchr(key, '=');
        if (value) *value++ = 0;
        if (i) fputc(',', out);
        json_string(out, key);
        fputc(':', out);
        json_string(out, value ? value : "");
    }
    fputc('}', out);
    fclose(out);
    return s;
}

/* JSON over several lines, as inspect prints it. */
static void pretty(const char *p, int depth) {
    for (; *p; p++) {
        if (*p == '"') {
            const char *end = skip_string(p);
            fwrite(p, 1, end - p, stdout);
            p = end - 1;
        } else if (*p == '{' || *p == '[') {
            putchar(*p);
            if (p[1] == '}' || p[1] == ']') putchar(*++p);
            else printf("\n%*s", 4 * ++depth, "");
        } else if (*p == '}' || *p == ']') printf("\n%*s%c", 4 * --depth, "", *p);
        else if (*p == ',') printf(",\n%*s", 4 * depth, "");
        else if (*p == ':') fputs(": ", stdout);
        else putchar(*p);
    }
}

/* ---- flags ---- */

enum kind { SWITCH, VALUE, REFUSE };
struct flag { const char *name; char letter; enum kind kind; struct list given; };

static struct list *given(struct flag *flags, const char *name) {
    static struct list none;
    for (; flags->name; flags++) if (!strcmp(flags->name, name)) return &flags->given;
    return &none;
}
static const char *value_of(struct flag *flags, const char *name) {
    struct list *l = given(flags, name);
    return l->n ? l->v[l->n - 1] : NULL;
}

/* Reads the flags, and returns the other arguments. SYNTAX is "docker rm [OPTIONS] CONTAINER...".
 * With LEADING, the flags end at the first argument, as for the command of a container. */
static struct list parse(const char *syntax, int argc, char **argv, struct flag *flags, int least, int leading) {
    struct list args = {0};
    char *command = strndup(syntax, strcspn(syntax, "[") - 1);
    const char *prefix = strstr(syntax, "buildx") ? "ERROR: " : "";
    int only = 0;
    for (int i = 0; i < argc; i++) {
        char *a = argv[i];
        if (only || a[0] != '-' || !a[1]) {
            add(&args, a);
            only |= leading;
            continue;
        }
        if (!strcmp(a, "--")) { only = 1; continue; }
        if (!strcmp(a, "--help") || !strcmp(a, "-h")) {
            printf("Usage:  %s\n\nOptions:\n", syntax);
            for (struct flag *f = flags; f->name; f++)
                printf("  %s--%s%s\n", f->letter ? text("-%c, ", f->letter) : "    ", f->name, f->kind == VALUE ? " value" : "");
            exit(0);
        }
        int is_long = a[1] == '-';
        size_t n = is_long ? strcspn(a + 2, "=") : 1;
        struct flag *f = flags;
        while (f->name && !(is_long ? strlen(f->name) == n && !strncmp(f->name, a + 2, n) : f->letter == a[1])) f++;
        if (!f->name) {
            if (is_long) fprintf(stderr, "%sunknown flag: --%.*s\n", prefix, (int)n, a + 2);
            else fprintf(stderr, "%sunknown shorthand flag: '%c' in %s\n", prefix, a[1], a);
            fprintf(stderr, "\nUsage:  %s\n\nRun '%s --help' for more information\n", syntax, command);
            exit(125);
        }
        char *value = is_long ? (a[2 + n] ? a + 3 + n : NULL) : a[2] ? a + 2 + (a[2] == '=') : NULL;
        if (f->kind == SWITCH && !is_long && a[2]) { /* -aq */
            add(&f->given, "true");
            a[1] = '-';
            argv[i--] = a + 1;
            continue;
        }
        if (f->kind == VALUE && !value && ++i >= argc) {
            fprintf(stderr, "%sflag needs an argument: %s\n\nUsage:  %s\n\nRun '%s --help' for more information\n", prefix, a, syntax, command);
            exit(125);
        }
        if (f->kind == REFUSE) fail(DENIED);
        if (f->kind == VALUE) add(&f->given, value ? value : argv[i]);
        else if (!value || strcmp(value, "false")) add(&f->given, "true");
    }
    if (args.n < least) {
        fprintf(stderr, "%sdocker: '%s' requires %s%d argument%s\n\nUsage:  %s\n\n%s '%s --help' for more information\n", prefix, command,
                *prefix ? "" : "at least ", least, least > 1 ? "s" : "", syntax, *prefix ? "Run" : "See", command);
        exit(1);
    }
    return args;
}

static int confirmed(struct flag *flags, const char *warning) {
    if (value_of(flags, "force")) return 1;
    printf("WARNING! %s\nAre you sure you want to continue? [y/N] ", warning);
    int c = getchar();
    return c == 'y' || c == 'Y';
}

/* The value of filter KEY, or NULL when FILTER is another. */
static const char *filter_value(const char *filter, const char *key) {
    size_t n = strlen(key);
    return !strncmp(filter, key, n) && filter[n] == '=' ? filter + n + 1 : NULL;
}
static int is_true(const char *s) { return !strcmp(s, "true") || !strcmp(s, "1"); }
static int has_label(struct list labels, const char *wanted) {
    for (int i = 0; i < labels.n; i++)
        if (!strcmp(labels.v[i], wanted) || (!strchr(wanted, '=') && !strncmp(labels.v[i], wanted, strlen(wanted)) && labels.v[i][strlen(wanted)] == '='))
            return 1;
    return 0;
}
static int like(const char *pattern, const char *s) {
    regex_t re;
    if (regcomp(&re, pattern, REG_EXTENDED | REG_NOSUB)) return 0;
    int found = !regexec(&re, s, 0, NULL, 0);
    regfree(&re);
    return found;
}
__attribute__((noreturn)) static void bad_filter(const char *filter) {
    fail(DAEMON "invalid filter '%.*s'", (int)strcspn(filter, "=!"), filter);
}

/* ---- images, containers and volumes ---- */

static struct list facts(const char *kind, const char *id, const char *name) { return lines(fact(kind, id, name)); }

/* Labels as Docker keeps them: one value per name, the last one given, by name. */
static struct list settled(struct list labels) {
    struct list kept = {0};
    for (int i = 0; i < labels.n; i++) {
        size_t n = strcspn(labels.v[i], "=");
        int again = 0;
        for (int j = i + 1; j < labels.n; j++) again |= strcspn(labels.v[j], "=") == n && !strncmp(labels.v[i], labels.v[j], n);
        if (!again) add(&kept, labels.v[i]);
    }
    if (kept.n) qsort(kept.v, kept.n, sizeof *kept.v, by_name);
    return kept;
}

/* NAME with the parts it can leave out: store -> store:latest. */
static char *full_ref(const char *name) {
    if (!strncmp(name, "docker.io/", 10)) name += 10;
    if (!strncmp(name, "library/", 8)) name += 8;
    const char *slash = strrchr(name, '/');
    return strchr(slash ? slash : name, ':') ? strdup(name) : text("%s:latest", name);
}
/* The name a registry knows it by. */
static char *registry_ref(const char *name) {
    char *ref = full_ref(name), *slash = strchr(ref, '/');
    if (!slash) return text("docker.io/library/%s", ref);
    return memchr(ref, '.', slash - ref) || memchr(ref, ':', slash - ref) ? ref : text("docker.io/%s", ref);
}
static char *unreachable(const char *name) {
    char *ref = registry_ref(name), *path = strchr(ref, '/') + 1, *host = strndup(ref, path - ref - 1), *tag = strrchr(path, ':');
    if (!strcmp(host, "docker.io")) host = "registry-1.docker.io";
    return text("failed to do request: Head \"https://%s/v2/%.*s/manifests/%s\": dial tcp: lookup %s on 127.0.0.53:53: no such host",
                host, (int)(tag - path), path, tag + 1, host);
}

static char *find_image(const char *name) {
    struct list ids = all("images");
    char *ref = full_ref(name);
    for (int i = 0; i < ids.n; i++) {
        struct list tags = facts("images", ids.v[i], "tags");
        for (int t = 0; t < tags.n; t++) if (!strcmp(tags.v[t], ref)) return ids.v[i];
    }
    if (!strncmp(name, "sha256:", 7)) name += 7;
    for (int i = 0; i < ids.n && strlen(name) >= 4; i++) if (!strncmp(ids.v[i], name, strlen(name))) return ids.v[i];
    return NULL;
}
static char *find_container(const char *name) {
    struct list ids = all("containers");
    for (int i = 0; i < ids.n; i++) if (!strcmp(known("containers", ids.v[i], "name"), name + (*name == '/'))) return ids.v[i];
    for (int i = 0; i < ids.n; i++) if (*name && !strncmp(ids.v[i], name, strlen(name))) return ids.v[i];
    return NULL;
}
static char *need_container(const char *name) {
    char *id = find_container(name);
    if (!id) fail(DAEMON "No such container: %s", name);
    return id;
}
static int is_running(const char *id) { return !strcmp(known("containers", id, "status"), "running"); }

/* The containers that use image ID, or have volume ID mounted. */
static struct list users_of(const char *kind, const char *id) {
    struct list found = {0}, ids = all("containers");
    for (int i = 0; i < ids.n; i++) {
        if (!strcmp(kind, "images")) {
            if (!strcmp(known("containers", ids.v[i], "image"), id)) add(&found, ids.v[i]);
            continue;
        }
        struct list mounts = facts("containers", ids.v[i], "mounts");
        for (int m = 0; m < mounts.n; m++)
            if (!strncmp(mounts.v[m], text("volume %s ", id), strlen(id) + 8)) { add(&found, ids.v[i]); break; }
    }
    return found;
}

static const char *sort_kind;
static int newest_first(const void *a, const void *b) {
    double x = number(sort_kind, *(char *const *)a, "created"), y = number(sort_kind, *(char *const *)b, "created");
    return (x < y) - (x > y);
}
static struct list newest(const char *kind) {
    struct list ids = all(kind);
    sort_kind = kind;
    if (ids.n) qsort(ids.v, ids.n, sizeof *ids.v, newest_first);
    return ids;
}

static double tree_size;
static int count_size(const char *path, const struct stat *st, int type, struct FTW *at) {
    (void)path; (void)at;
    if (type == FTW_F) tree_size += st->st_size;
    return 0;
}
static double size_of(const char *path) {
    tree_size = 0;
    nftw(path, count_size, 16, FTW_PHYS);
    return tree_size;
}
static double container_size(const char *id) { return is_dir(place("containers", id)) ? 4096 + size_of(text("%s/output", place("containers", id))) : 0; }

/* ---- copying ---- */

static struct list ignored; /* the patterns in .dockerignore */

static int is_ignored(const char *path) {
    int skip = 0;
    for (int i = 0; i < ignored.n; i++) {
        char *p = ignored.v[i];
        int keep = *p == '!';
        p += keep;
        while (*p == '/') p++;
        if (!strncmp(p, "**/", 3)) p += 3;
        size_t n = strlen(p);
        while (n && strchr("/ \r", p[n - 1])) p[--n] = 0;
        if (!n || *p == '#') continue;
        const char *base = strrchr(path, '/');
        if (!fnmatch(p, path, FNM_PATHNAME | FNM_LEADING_DIR) || (base && !fnmatch(p, base + 1, 0))) skip = !keep;
    }
    return skip;
}

/* Copies FROM to TO. PATH is where FROM is in the build context, or NULL outside a build. */
static void copy(const char *from, const char *to, const char *path) {
    struct stat st;
    if (stat(from, &st)) return;
    if (S_ISDIR(st.st_mode)) {
        make_dirs(to);
        struct list names = entries(from);
        for (int i = 0; i < names.n; i++) {
            char *inner = path ? (*path ? text("%s/%s", path, names.v[i]) : names.v[i]) : NULL;
            if (!inner || !is_ignored(inner)) copy(text("%s/%s", from, names.v[i]), text("%s/%s", to, names.v[i]), inner);
        }
        return;
    }
    char *folder = strdup(to), *slash = strrchr(folder, '/');
    if (slash && slash != folder) { *slash = 0; make_dirs(folder); }
    FILE *in = fopen(from, "r"), *out = fopen(to, "w");
    if (!out) fail(DAEMON "open %s: %s", to, strerror(errno));
    char part[65536];
    for (size_t n; in && (n = fread(part, 1, sizeof part, in)) > 0;) fwrite(part, 1, n, out);
    if (in) fclose(in);
    fclose(out);
    chmod(to, st.st_mode & 0777);
}

/* ---- build cache ---- */

/* A record is shared while an image has its layer. */
static int is_shared(const char *id) {
    struct list images = all("images");
    for (int i = 0; i < images.n; i++) {
        struct list layers = facts("images", images.v[i], "layers");
        for (int l = 0; l < layers.n; l++) if (!strcmp(layers.v[l], id)) return 1;
    }
    return 0;
}

/* The record for KEY, made if it isn't there. *FRESH says which. */
static char *cache_record(const char *key, const char *type, const char *what, double size, int *fresh) {
    struct list ids = all("cache");
    char *id = NULL;
    for (int i = 0; i < ids.n && !id; i++) if (!strcmp(known("cache", ids.v[i], "key"), key)) id = ids.v[i];
    if ((*fresh = !id)) {
        id = random_id(25, BASE36);
        make_dirs(place("cache", id));
        put("cache", id, "key", key);
        put("cache", id, "type", type);
        put("cache", id, "description", what);
        put("cache", id, "size", text("%.0f", size));
        put("cache", id, "created", stamp(now()));
    }
    put("cache", id, "count", text("%.0f", number("cache", id, "count") + 1));
    put("cache", id, "used", stamp(now()));
    return id;
}

static int cache_matches(const char *id, struct list *filters) {
    int wanted = 0;
    for (int i = 0; i < filters->n; i++)
        if (filter_value(filters->v[i], "id") && ++wanted > 1) fail("ERROR: \"id\" filter expects only one value");
    for (int i = 0; i < filters->n; i++) {
        const char *f = filters->v[i], *v;
        if ((v = filter_value(f, "id"))) { if (!like(v, id)) return 0; }
        else if ((v = filter_value(f, "until"))) { if (number("cache", id, "used") > until(v)) return 0; }
        else fail(DENIED);
    }
    return 1;
}

/* The records a prune takes. Those that an image shares stay without ALL. */
static struct list prunable_cache(int everything, struct list *filters) {
    struct list found = {0}, ids = newest("cache");
    for (int i = 0; i < ids.n; i++) if ((everything || !is_shared(ids.v[i])) && cache_matches(ids.v[i], filters)) add(&found, ids.v[i]);
    return found;
}

static int builder_prune(int argc, char **argv) {
    struct flag flags[] = {{"all", 'a', SWITCH, {0}}, {"filter", 0, VALUE, {0}}, {"force", 'f', SWITCH, {0}}, {"builder", 0, VALUE, {0}},
                           {"verbose", 0, SWITCH, {0}}, {"max-used-space", 0, REFUSE, {0}}, {"min-free-space", 0, REFUSE, {0}},
                           {"reserved-space", 0, REFUSE, {0}}, {"keep-storage", 0, REFUSE, {0}}, {"timeout", 0, VALUE, {0}}, {NULL, 0, 0, {0}}};
    parse("docker buildx prune", argc, argv, flags, 0, 0);
    int everything = value_of(flags, "all") != NULL;
    if (!confirmed(flags, everything ? "This will remove all build cache." : "This will remove all dangling build cache.")) return 0;
    struct list gone = prunable_cache(everything, given(flags, "filter"));
    double total = 0;
    if (gone.n) puts("ID\t\t\t\t\t\tRECLAIMABLE\tSIZE\t\tLAST ACCESSED");
    for (int i = 0; i < gone.n; i++) {
        double size = number("cache", gone.v[i], "size");
        int is_source = !strncmp(known("cache", gone.v[i], "type"), "source", 6);
        printf("%-40s\ttrue \t\t%-10s\t%s\n", text("%s%s", gone.v[i], is_source ? "*" : ""), human(size, 4), ago(number("cache", gone.v[i], "used")));
        total += size;
        remove_tree(place("cache", gone.v[i]));
    }
    printf("Total:\t%s\n", human(total, 4));
    return 0;
}

static int builder_du(int argc, char **argv) {
    struct flag flags[] = {{"filter", 0, VALUE, {0}}, {"builder", 0, VALUE, {0}}, {"format", 0, REFUSE, {0}}, {"timeout", 0, VALUE, {0}}, {"verbose", 0, SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker buildx du", argc, argv, flags, 0, 0);
    struct list rows = {0}, ids = newest("cache");
    double shared = 0, own = 0;
    add(&rows, "ID\tRECLAIMABLE\tSIZE\tLAST ACCESSED");
    for (int i = 0; i < ids.n; i++) {
        char *id = ids.v[i], *type = known("cache", id, "type");
        if (!cache_matches(id, given(flags, "filter"))) continue;
        double size = number("cache", id, "size"), used = number("cache", id, "used");
        int is_source = !strncmp(type, "source", 6), both = is_shared(id);
        if (both) shared += size; else own += size;
        if (value_of(flags, "verbose"))
            printf("ID:           %s\nCreated at:   %s\nMutable:      %s\nReclaimable:  true\nShared:       %s\nSize:         %s\nDescription:  %s\n"
                   "Usage count:  %.0f\nLast used:    %s\nType:         %s\n\n", id, date(number("cache", id, "created"), PLAIN), is_source ? "true" : "false",
                   both ? "true" : "false", human(size, 4), known("cache", id, "description"), number("cache", id, "count"), ago(used), type);
        add(&rows, text("%s%s\ttrue\t%s%s\t%s", id, is_source ? "*" : "", human(size, 4), both ? "*" : "", ago(used)));
    }
    if (!value_of(flags, "verbose") && rows.n > 1) print_table(&rows);
    if (!given(flags, "filter")->n) {
        if (shared > 0) printf("Shared:\t\t%s\nPrivate:\t%s\n", human(shared, 4), human(own, 4));
        printf("Reclaimable:\t%s\nTotal:\t\t%s\n", human(shared + own, 4), human(shared + own, 4));
    }
    return 0;
}

/* ---- build ---- */

static struct list variables; /* ARG and ENV so far, as NAME=value */

static const char *variable(const char *name, size_t n) {
    for (int i = variables.n - 1; i >= 0; i--)
        if (!strncmp(variables.v[i], name, n) && variables.v[i][n] == '=') return variables.v[i] + n + 1;
    return NULL;
}

static char *expand(const char *s) {
    char *result;
    size_t size;
    FILE *out = open_memstream(&result, &size);
    while (*s) {
        if (*s == '\\' && s[1] == '$') { fputc('$', out); s += 2; continue; }
        if (*s != '$') { fputc(*s++, out); continue; }
        int braced = s[1] == '{';
        const char *name = s + 1 + braced;
        size_t n = strspn(name, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_");
        if (!n) { fputc(*s++, out); continue; }
        const char *value = variable(name, n), *end = braced ? strchr(name, '}') : name + n;
        if (!end) end = name + n;
        if ((!value || !*value) && braced && !strncmp(name + n, ":-", 2)) value = strndup(name + n + 2, end - name - n - 2);
        fputs(value ? value : "", out);
        s = end + (braced && *end);
    }
    fclose(out);
    return result;
}

/* The words of an instruction: a JSON array, or words with quotes. */
static struct list words(const char *s) {
    struct list l = {0};
    s += strspn(s, " \t");
    if (*s == '[') {
        for (s++; *s && *s != ']';) {
            if (*s != '"') { s++; continue; }
            const char *end = skip_string(s);
            add(&l, plain(strndup(s, end - s)));
            s = end;
        }
        return l;
    }
    while (*s) {
        char *word;
        size_t size;
        FILE *out = open_memstream(&word, &size);
        for (char quote = 0; *s && (quote || !isspace((unsigned char)*s)); s++) {
            if (quote ? *s == quote : *s == '"' || *s == '\'') quote = quote ? 0 : *s;
            else fputc(*s, out);
        }
        fclose(out);
        add(&l, word);
        s += strspn(s, " \t");
    }
    return l;
}

/* A path in the image, from its root: relative ones start in WORKDIR. */
static char *image_path(const char *workdir, const char *path) {
    while (!strncmp(path, "./", 2)) path += 2;
    if (!strcmp(path, ".")) path = "";
    return *path == '/' ? strdup(path) : text("%s%s%s", workdir, workdir[strlen(workdir) - 1] == '/' ? "" : "/", path);
}

static unsigned long long hash(unsigned long long h, const char *data, size_t n) {
    while (n--) h = (h ^ (unsigned char)*data++) * 1099511628211ULL;
    return h;
}
static unsigned long long hash_tree(unsigned long long h, const char *path) {
    h = hash(h, path, strlen(path));
    if (is_dir(path)) {
        struct list names = entries(path);
        for (int i = 0; i < names.n; i++) h = hash_tree(h, text("%s/%s", path, names.v[i]));
        return h;
    }
    char part[65536];
    FILE *in = fopen(path, "r");
    for (size_t n; in && (n = fread(part, 1, sizeof part, in)) > 0;) h = hash(h, part, n);
    if (in) fclose(in);
    return h;
}

struct step { char *word, *rest, *line; int at; };
static struct list source; /* the Dockerfile's lines */
static const char *source_name;
static FILE *progress;

/* Ends a build the way BuildKit does: the step, the lines around it, the reason. */
__attribute__((noreturn)) static void build_failed(int at, const char *step, const char *shown, const char *why) {
    if (step) fprintf(progress, "------\n > %s:\n%s------\n", step, shown);
    if (at) {
        fprintf(stderr, "%s:%d\n--------------------\n", source_name, at);
        for (int i = at > 2 ? at - 2 : 1; i <= at + 2 && i <= source.n + 1; i++)
            fprintf(stderr, "%4d | %s %s\n", i, i == at ? ">>>" : "   ", i <= source.n ? source.v[i - 1] : "");
        fprintf(stderr, "--------------------\n");
    }
    fail("ERROR: failed to build: failed to solve: %s", why);
}

static void tag_image(const char *id, const char *ref) {
    struct list ids = all("images");
    for (int i = 0; i < ids.n; i++) {
        struct list tags = facts("images", ids.v[i], "tags"), kept = {0};
        for (int t = 0; t < tags.n; t++) if (strcmp(tags.v[t], ref)) add(&kept, tags.v[t]);
        if (kept.n == tags.n && strcmp(ids.v[i], id)) continue;
        if (!strcmp(ids.v[i], id)) add(&kept, ref);
        if (kept.n) put_list("images", ids.v[i], "tags", &kept);
        else if (users_of("images", ids.v[i]).n) unlink(text("%s/tags", place("images", ids.v[i])));
        else remove_tree(place("images", ids.v[i])); /* its last name went to the new one */
    }
}

static int build(int argc, char **argv) {
    struct flag flags[] = {
        {"tag", 't', VALUE, {0}}, {"file", 'f', VALUE, {0}}, {"build-arg", 0, VALUE, {0}}, {"label", 0, VALUE, {0}}, {"quiet", 'q', SWITCH, {0}},
        {"no-cache", 0, SWITCH, {0}}, {"progress", 0, VALUE, {0}}, {"pull", 0, REFUSE, {0}}, {"rm", 0, SWITCH, {0}}, {"force-rm", 0, SWITCH, {0}},
        {"load", 0, SWITCH, {0}}, {"iidfile", 0, REFUSE, {0}}, {"platform", 0, VALUE, {0}}, {"network", 0, VALUE, {0}}, {"provenance", 0, VALUE, {0}},
        {"sbom", 0, VALUE, {0}}, {"builder", 0, VALUE, {0}}, {"target", 0, REFUSE, {0}}, {"output", 'o', REFUSE, {0}}, {"push", 0, REFUSE, {0}},
        {"secret", 0, REFUSE, {0}}, {"ssh", 0, REFUSE, {0}}, {"cache-from", 0, REFUSE, {0}}, {"cache-to", 0, REFUSE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker buildx build [OPTIONS] PATH | URL | -", argc, argv, flags, 1, 0);
    const char *context = args.v[0], *file = value_of(flags, "file");
    int quiet = value_of(flags, "quiet") != NULL, n = 0;
    if (args.n > 1 || !strcmp(context, "-") || strstr(context, "://")) fail("ERROR: failed to build: " DENIED);
    if (!is_dir(context)) fail("ERROR: failed to build: unable to prepare context: path \"%s\" not found", context);
    if (!file) file = text("%s/Dockerfile", context);
    int from_stdin = !strcmp(file, "-");
    source_name = from_stdin ? "Dockerfile" : strrchr(file, '/') ? strrchr(file, '/') + 1 : file;
    progress = quiet ? fopen("/dev/null", "w") : stderr;
    fprintf(progress, "#0 building with \"default\" instance using docker driver\n\n#1 [internal] load build definition from %s\n", source_name);
    FILE *in = from_stdin ? stdin : fopen(file, "r");
    char *dockerfile = in ? slurp(in) : NULL;
    if (in) fclose(in);
    fprintf(progress, "#1 transferring dockerfile: %s done\n#1 DONE 0.0s\n", in ? human(strlen(dockerfile) + 32, 4) : "2B");
    if (!in) build_failed(0, NULL, NULL, text("failed to read dockerfile: open %s: no such file or directory", source_name));
    source = lines(strdup(dockerfile));

    struct step steps[256];
    static const char *instructions = "ADD ARG CMD COPY ENTRYPOINT ENV EXPOSE FROM HEALTHCHECK LABEL MAINTAINER ONBUILD RUN SHELL STOPSIGNAL USER VOLUME WORKDIR";
    for (int i = 0; i < source.n && n < 256; i++) {
        char *line = source.v[i] + strspn(source.v[i], " \t");
        int at = i + 1;
        if (!*line || *line == '#') continue;
        line = strdup(line);
        for (size_t end; (end = strlen(line)) && line[end - 1] == '\\' && i + 1 < source.n;) {
            line[end - 1] = 0;
            i++;
            line = text("%s%s", line, source.v[i] + strspn(source.v[i], " \t"));
        }
        struct step s = {strndup(line, strcspn(line, " \t")), NULL, line, at};
        s.rest = line + strlen(s.word) + strspn(line + strlen(s.word), " \t");
        for (char *c = s.word; *c; c++) *c = toupper((unsigned char)*c);
        const char *found = strstr(instructions, s.word);
        if (!found || (found > instructions && found[-1] != ' ') || !strchr(" ", found[strlen(s.word)]))
            build_failed(at, NULL, NULL, text("dockerfile parse error on line %d: unknown instruction: %s", at, s.word));
        steps[n++] = s;
    }
    if (!n) build_failed(0, NULL, NULL, "file with no instructions");

    /* What the image starts from. */
    int first = 0, layers = 1, copies = 0;
    struct list *build_args = given(flags, "build-arg");
    while (first < n && !strcmp(steps[first].word, "ARG")) add(&variables, steps[first++].rest);
    if (first == n || strcmp(steps[first].word, "FROM")) build_failed(steps[0].at, NULL, NULL, "dockerfile parse error: no build stage in current context");
    for (int i = first + 1; i < n; i++) {
        if (!strcmp(steps[i].word, "FROM") || strstr(steps[i].rest, "--from=")) build_failed(steps[i].at, NULL, NULL, DENIED);
        layers += is_one_of(steps[i].word, "COPY ADD RUN WORKDIR");
        copies += is_one_of(steps[i].word, "COPY ADD");
    }
    struct list from = words(expand(steps[first].rest));
    int name_at = 0;
    while (name_at + 1 < from.n && !strncmp(from.v[name_at], "--", 2)) name_at++;
    char *base_name = from.n ? from.v[name_at] : "", *base = find_image(base_name), *ref = registry_ref(base_name);
    int step = 2;
    fprintf(progress, "\n#%d [internal] load metadata for %s\n", step, ref);
    if (!base) {
        char *why = unreachable(base_name);
        fprintf(progress, "#%d ERROR: %s\n", step, why);
        build_failed(steps[first].at, text("[internal] load metadata for %s", ref), "",
                     text("%s: failed to resolve source metadata for %s: %s", base_name, ref, why));
    }
    fprintf(progress, "#%d DONE 0.0s\n", step++);
    in = fopen(text("%s/.dockerignore", context), "r");
    char *ignore = in ? slurp(in) : "";
    if (in) fclose(in);
    ignored = lines(strdup(ignore));
    fprintf(progress, "\n#%d [internal] load .dockerignore\n#%d transferring context: %s done\n#%d DONE 0.0s\n", step, step, human(strlen(ignore) + 2, 4), step);
    step++;

    /* The image takes shape under a name that no list shows. */
    char *id = random_id(64, HEX), *new = place("building", id), *root = text("%s/root", new), *workdir = known("images", base, "workdir");
    int fresh;
    if (!*workdir) workdir = "/";
    make_dirs(root);
    copy(text("%s/root", place("images", base)), root, NULL);
    struct list env = facts("images", base, "env"), labels = facts("images", base, "labels"), chain = facts("images", base, "layers");
    struct list command = facts("images", base, "command"), entrypoint = facts("images", base, "entrypoint");
    for (int i = 0; i < env.n; i++) add(&variables, env.v[i]);
    double added = 0;
    for (int i = first + 1; i < n; i++) if (is_one_of(steps[i].word, "COPY ADD")) {
        struct list w = words(expand(steps[i].rest));
        for (int j = 0; j + 1 < w.n; j++) if (strncmp(w.v[j], "--", 2)) added += size_of(text("%s/%s", context, w.v[j]));
    }
    if (copies) {
        fprintf(progress, "\n#%d [internal] load build context\n#%d transferring context: %s done\n#%d DONE 0.0s\n", step, step, human(added + 31, 4), step);
        step++;
    }
    char *digest = text("%s@sha256:%s", ref, base), *here = realpath(context, NULL);
    fprintf(progress, "\n#%d [1/%d] FROM %s\n#%d resolve %s 0.0s done\n#%d DONE 0.0s\n", step, layers, digest, step, digest, step);
    step++;
    unsigned long long key = hash(14695981039346656037ULL, base, 64);
    int layer = 1;
    if (value_of(flags, "no-cache")) key = hash(key, id, 64);

    for (int i = first + 1; i < n; i++) {
        char *word = steps[i].word, *rest = steps[i].rest;
        struct list w = words(expand(rest));
        if (!strcmp(word, "ARG")) {
            size_t len = strcspn(rest, "=");
            char *value = rest[len] ? w.v[0] : NULL;
            for (int a = 0; a < build_args->n; a++) if (!strncmp(build_args->v[a], rest, len) && strchr("=", build_args->v[a][len])) {
                value = build_args->v[a];
                if (!value[len]) value = text("%s=%s", value, getenv(value) ? getenv(value) : "");
            }
            if (value) add(&variables, value);
        } else if (is_one_of(word, "ENV LABEL")) {
            if (w.n == 2 && !strchr(w.v[0], '=')) { w.v[0] = text("%s=%s", w.v[0], w.v[1]); w.n = 1; } /* ENV NAME value */
            for (int j = 0; j < w.n; j++) {
                add(*word == 'E' ? &env : &labels, w.v[j]);
                if (*word == 'E') add(&variables, w.v[j]);
            }
        } else if (is_one_of(word, "CMD ENTRYPOINT")) {
            if (rest[0] != '[') { /* the form that needs a shell */
                w = (struct list){0};
                add(&w, "/bin/sh"), add(&w, "-c"), add(&w, rest);
            }
            if (*word == 'C') command = w;
            else entrypoint = w, command = (struct list){0};
        } else if (is_one_of(word, "WORKDIR COPY ADD RUN")) {
            char *title = text("[%d/%d] %s", ++layer, layers, expand(steps[i].line));
            fprintf(progress, "\n#%d %s\n", step, title);
            if (!strcmp(word, "RUN")) {
                const char *why = "runc run failed: unable to start container process: error during container init: exec: \"/bin/sh\": stat /bin/sh: no such file or directory";
                char *end = text("process \"/bin/sh -c %s\" did not complete successfully: exit code: 1", rest);
                fprintf(progress, "#%d 0.114 %s\n#%d ERROR: %s\n", step, why, step, end);
                remove_tree(new);
                build_failed(steps[i].at, title, text("0.114 %s\n", why), end);
            }
            key = hash(key, steps[i].line, strlen(steps[i].line));
            double size = 512;
            if (!strcmp(word, "WORKDIR")) {
                workdir = image_path(workdir, w.v[0]);
                make_dirs(text("%s%s", root, workdir));
            } else {
                struct list paths = {0};
                for (int j = 0; j < w.n; j++) if (strncmp(w.v[j], "--", 2)) add(&paths, w.v[j]);
                if (paths.n < 2) { remove_tree(new); build_failed(steps[i].at, NULL, NULL, text("dockerfile parse error on line %d: %s requires at least two arguments, but only one was provided. Destination could not be determined", steps[i].at, word)); }
                char *last = paths.v[paths.n - 1], *to = text("%s%s", root, image_path(workdir, last));
                int into = last[strlen(last) - 1] == '/' || paths.n > 2 || is_dir(to) || !strcmp(last, ".");
                for (int j = 0; j < paths.n - 1; j++) {
                    char *p = paths.v[j];
                    while (*p == '/' || !strncmp(p, "./", 2)) p += *p == '/' ? 1 : 2;
                    if (!strcmp(p, ".")) p = "";
                    size_t len = strlen(p);
                    if (len && p[len - 1] == '/') p[len - 1] = 0;
                    char *real = realpath(text("%s/%s", context, p), NULL);
                    if (!real || strncmp(real, here, strlen(here)) || (*p && is_ignored(p))) {
                        char *why = text("failed to calculate checksum of ref %s::%s: \"/%s\": not found", random_id(25, BASE36), random_id(25, BASE36), p);
                        fprintf(progress, "#%d ERROR: %s\n", step, why);
                        remove_tree(new);
                        build_failed(steps[i].at, title, "", text("failed to compute cache key: %s", why));
                    }
                    const char *name = strrchr(p, '/') ? strrchr(p, '/') + 1 : p;
                    copy(real, into && !is_dir(real) ? text("%s/%s", to, name) : to, p);
                    key = hash_tree(key, real);
                    size += size_of(real);
                }
            }
            add(&chain, cache_record(text("%016llx", key), "regular", title, size, &fresh));
            fprintf(progress, fresh ? "#%d DONE 0.0s\n" : "#%d CACHED\n", step++);
        }
    }
    /* The folders a build is sent are cached too. */
    char *from_here = text("%016llx", hash(14695981039346656037ULL, here, strlen(here)));
    cache_record(text("dockerfile %s", from_here), "source.local", "local source for dockerfile", strlen(dockerfile) + 512, &fresh);
    if (copies) cache_record(text("context %s", from_here), "source.local", "local source for context", added + 512, &fresh);

    for (int i = 0; i < given(flags, "label")->n; i++) add(&labels, given(flags, "label")->v[i]);
    labels = settled(labels);
    copy(text("%s/program", place("images", base)), text("%s/program", new), NULL);
    make_dirs(STATE "/images");
    rename(new, place("images", id));
    rmdir(STATE "/building");
    put("images", id, "created", stamp(now()));
    put("images", id, "size", text("%.0f", number("images", base, "size") + added));
    put("images", id, "workdir", workdir);
    put("images", id, "from", base);
    put("images", id, "runs", known("images", base, "runs")[0] ? known("images", base, "runs") : known("images", base, "entrypoint"));
    put_list("images", id, "env", &env);
    put_list("images", id, "labels", &labels);
    put_list("images", id, "layers", &chain);
    put_list("images", id, "command", &command);
    put_list("images", id, "entrypoint", &entrypoint);
    fprintf(progress, "\n#%d exporting to image\n#%d exporting layers 0.0s done\n#%d exporting manifest sha256:%s done\n#%d exporting config sha256:%s done\n"
            "#%d exporting attestation manifest sha256:%s done\n#%d exporting manifest list sha256:%s done\n",
            step, step, step, random_id(64, HEX), step, random_id(64, HEX), step, random_id(64, HEX), step, id);
    struct list *tags = given(flags, "tag");
    for (int i = 0; i < tags->n; i++) {
        tag_image(id, full_ref(tags->v[i]));
        fprintf(progress, "#%d naming to %s done\n#%d unpacking to %s 0.0s done\n", step, registry_ref(tags->v[i]), step, registry_ref(tags->v[i]));
    }
    fprintf(progress, "#%d DONE 0.1s\n", step);
    if (quiet) printf("sha256:%s\n", id);
    return 0;
}

/* ---- running a container ---- */

static void remove_volume(const char *name) { remove_tree(place("volumes", name)); }

static void remove_container(const char *id, int volumes) {
    struct list mounts = facts("containers", id, "mounts");
    make_dirs(place("ended", id)); /* for a docker wait that still looks */
    put("ended", id, "exit", known("containers", id, "exit"));
    if (!fact("containers", id, "started")) put("ended", id, "unused", "true");
    remove_tree(place("containers", id));
    for (int i = 0; volumes && i < mounts.n; i++) {
        struct list m = words(mounts.v[i]);
        if (!strcmp(m.v[0], "volume") && fact("volumes", m.v[1], "anonymous") && !users_of("volumes", m.v[1]).n) remove_volume(m.v[1]);
    }
}

static char *make_volume(const char *name, struct list *labels) {
    char *id = name ? strdup(name) : random_id(64, HEX);
    if (exists(place("volumes", id))) return id;
    if (strspn(id, BASE36 "ABCDEFGHIJKLMNOPQRSTUVWXYZ_.-") != strlen(id) || strlen(id) < 2 || strchr("_.-", *id))
        fail(DAEMON "create %s: \"%s\" includes invalid characters for a local volume name, only \"[a-zA-Z0-9][a-zA-Z0-9_.-]\" are allowed. "
             "If you intended to pass a host directory, use absolute path", id, id);
    make_dirs(text("%s/_data", place("volumes", id)));
    put("volumes", id, "created", stamp(now()));
    if (!name) put("volumes", id, "anonymous", "true");
    if (labels) put_list("volumes", id, "labels", labels);
    return id;
}

/* Notes a mount in LIST as "volume NAME /to" or "bind /from /to". */
static void note_mount(struct list *mounts, const char *type, const char *from, const char *to) {
    if (*to != '/') fail("docker: " DAEMON "invalid mount config for type \"%s\": invalid mount path: '%s' mount path must be absolute", type, to);
    if (!strcmp(type, "bind")) {
        char *abs = *from == '/' ? strdup(from) : text("%s/%s", getcwd(NULL, 0), from);
        make_dirs(abs);
        from = realpath(abs, NULL) ? realpath(abs, NULL) : abs;
    } else from = make_volume(from && *from ? from : NULL, NULL);
    add(mounts, text("%s %s %s", type, from, to));
}

static void read_mounts(struct flag *flags, struct list *mounts) {
    struct list *v = given(flags, "volume"), *m = given(flags, "mount");
    for (int i = 0; i < v->n; i++) {
        char *rest = strdup(v->v[i]), *from = strsep(&rest, ":"), *to = strsep(&rest, ":");
        if (!to) note_mount(mounts, "volume", NULL, from);
        else note_mount(mounts, strchr("/.", *from) ? "bind" : "volume", from, to);
    }
    for (int i = 0; i < m->n; i++) {
        char *rest = strdup(m->v[i]), *type = "volume", *from = NULL, *to = "", *part;
        while ((part = strsep(&rest, ","))) {
            char *value = strchr(part, '=');
            if (!value) continue;
            *value++ = 0;
            if (!strcmp(part, "type")) type = value;
            else if (is_one_of(part, "source src")) from = value;
            else if (is_one_of(part, "target dst destination")) to = value;
        }
        if (!strcmp(type, "tmpfs")) continue;
        if (!strcmp(type, "bind") && (!from || !exists(from)))
            fail("docker: " DAEMON "invalid mount config for type \"bind\": bind source path does not exist: %s\n\nRun 'docker run --help' for more information", from ? from : "");
        note_mount(mounts, type, from, to);
    }
}

static char *create(struct flag *flags, struct list args, const char *command_name) {
    const char *name = value_of(flags, "name"), *entry = value_of(flags, "entrypoint");
    char *image = find_image(args.v[0]);
    char *more = text("\n\nRun 'docker %s --help' for more information", command_name);
    if (!image) {
        fprintf(stderr, "Unable to find image '%s' locally\n", full_ref(args.v[0]));
        fprintf(stderr, "docker: " DAEMON "failed to resolve reference \"%s\": %s%s\n", registry_ref(args.v[0]), unreachable(args.v[0]), more);
        exit(125);
    }
    if (!exists(text("%s/program", place("images", image)))) fail("docker: " DENIED "%s", more); /* it can only be looked at */
    if (name) {
        struct list ids = all("containers");
        for (int i = 0; i < ids.n; i++) if (!strcmp(known("containers", ids.v[i], "name"), name)) {
            fprintf(stderr, "docker: " DAEMON "Conflict. The container name \"/%s\" is already in use by container \"%s\". "
                    "You have to remove (or rename) that container to be able to reuse that name.%s\n", name, ids.v[i], more);
            exit(125);
        }
    } else {
        static const char *left[] = {"brave", "calm", "eager", "gifted", "jolly", "keen", "quiet", "sharp", "vivid", "zealous"},
                          *right[] = {"bohr", "curie", "euler", "hopper", "lovelace", "noether", "pascal", "raman", "turing", "wozniak"};
        char *dice = random_id(3, "0123456789");
        name = text("%s_%s%s", left[dice[0] - '0'], right[dice[1] - '0'], find_container(text("%s_%s", left[dice[0] - '0'], right[dice[1] - '0'])) ? dice : "");
    }
    struct list mounts = {0}, command = {0}, env = facts("images", image, "env"), labels = facts("images", image, "labels");
    read_mounts(flags, &mounts);
    for (int i = 0; i < mounts.n; i++) for (int j = 0; j < mounts.n; j++) { /* one inside another would be made in the folder outside */
        char *outer = text("%s/", words(mounts.v[i]).v[2]);
        if (!strncmp(words(mounts.v[j]).v[2], outer, strlen(outer))) fail("docker: " DENIED "%s", more);
    }
    if (entry && *entry) add(&command, entry);
    else { struct list e = facts("images", image, "entrypoint"); for (int i = 0; i < e.n; i++) add(&command, e.v[i]); }
    if (args.n > 1) for (int i = 1; i < args.n; i++) add(&command, args.v[i]);
    else if (!entry) { struct list c = facts("images", image, "command"); for (int i = 0; i < c.n; i++) add(&command, c.v[i]); }
    struct list *files = given(flags, "env-file"), *set = given(flags, "env"), *label = given(flags, "label");
    for (int i = 0; i < files->n; i++) {
        FILE *in = fopen(files->v[i], "r");
        if (!in) fail("docker: open %s: no such file or directory%s", files->v[i], more);
        struct list l = lines(slurp(in));
        for (int j = 0; j < l.n; j++) if (*l.v[j] && *l.v[j] != '#') add(&env, l.v[j]);
    }
    for (int i = 0; i < set->n; i++) add(&env, strchr(set->v[i], '=') || !getenv(set->v[i]) ? set->v[i] : text("%s=%s", set->v[i], getenv(set->v[i])));
    for (int i = 0; i < label->n; i++) add(&labels, label->v[i]);
    labels = settled(labels);

    char *id = random_id(64, HEX), *root = text("%s/root", place("containers", id));
    make_dirs(root);
    copy(text("%s/root", place("images", image)), root, NULL);
    for (int i = 0; i < mounts.n; i++) {
        struct list m = words(mounts.v[i]);
        char *at = text("%s%s", root, m.v[2]);
        size_t end = strlen(at);
        if (at[end - 1] == '/') at[end - 1] = 0;
        remove_tree(at);
        make_dirs(strndup(at, strrchr(at, '/') - at));
        if (symlink(!strcmp(m.v[0], "volume") ? text("%s/_data", place("volumes", m.v[1])) : m.v[1], at)) fail(DAEMON "mount %s: %s", m.v[2], strerror(errno));
    }
    put("containers", id, "name", name);
    put("containers", id, "image", image);
    put("containers", id, "ref", args.v[0]);
    put("containers", id, "status", "created");
    put("containers", id, "exit", "0");
    put_list("containers", id, "args", &command);
    put_list("containers", id, "env", &env);
    put_list("containers", id, "labels", &labels);
    put_list("containers", id, "mounts", &mounts);
    if (value_of(flags, "rm")) put("containers", id, "remove", "true");
    put("containers", id, "created", stamp(now()));
    return id;
}

/* Whether the image has the program that the container is to run; it has only one. */
static int can_start(const char *id, const char *command_name) {
    struct list args = facts("containers", id, "args");
    char *image = known("containers", id, "image"), *has = known("images", image, "runs");
    if (!*has) has = known("images", image, "entrypoint");
    char *base = strrchr(has, '/') ? strrchr(has, '/') + 1 : has;
    if (args.n && (!strcmp(args.v[0], has) || !strcmp(args.v[0], base))) return 1;
    const char *what = args.n ? args.v[0] : "";
    fprintf(stderr, "%s" DAEMON "failed to create task for container: failed to create shim task: OCI runtime create failed: runc create failed: "
            "unable to start container process: error during container init: exec: \"%s\": %s\n", strcmp(command_name, "run") ? "" : "docker: ", what,
            *what == '/' ? text("stat %s: no such file or directory", what) : "executable file not found in $PATH");
    if (!strcmp(command_name, "run")) fputs("\nRun 'docker run --help' for more information\n", stderr);
    return 0;
}

/* Runs a container to its end, keeps its output, and shows it when SHOW is set. READY gets a byte once it runs. */
static int supervise(const char *id, int show, int ready) {
    int out[2], err[2], status;
    char *folder = place("containers", id);
    struct list args = facts("containers", id, "args"), env = facts("containers", id, "env");
    if (pipe2(out, O_CLOEXEC) || pipe2(err, O_CLOEXEC)) exit(1);
    char *program = text("%s/program", place("images", known("containers", id, "image")));
    FILE *log = fopen(text("%s/output", folder), "ae");
    fflush(NULL);
    pid_t pid = fork();
    if (pid == 0) {
        setpgid(0, 0);
        int nothing = open("/dev/null", O_RDONLY);
        dup2(nothing, 0), dup2(out[1], 1), dup2(err[1], 2);
        clearenv();
        setenv("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", 1);
        setenv("HOSTNAME", strndup(id, 12), 1);
        for (int i = 0; i < env.n; i++) putenv(env.v[i]);
        if (chdir(text("%s/root", folder))) _exit(126);
        execv(program, args.v);
        _exit(126);
    }
    setpgid(pid, pid);
    close(out[1]), close(err[1]);
    put("containers", id, "pid", text("%d", pid));
    put("containers", id, "started", stamp(now()));
    put("containers", id, "status", "running");
    if (ready >= 0) { if (write(ready, "1", 1) < 0) exit(1); close(ready); }
    struct pollfd fds[2] = {{out[0], POLLIN, 0}, {err[0], POLLIN, 0}};
    for (int open = 2; open && poll(fds, 2, -1) >= 0;)
        for (int i = 0; i < 2; i++) {
            char part[4096];
            if (!fds[i].revents) continue;
            ssize_t n = read(fds[i].fd, part, sizeof part);
            if (n <= 0) { fds[i].fd = -1; open--; continue; }
            if (log) { fprintf(log, "%d %zd\n", i + 1, n); fwrite(part, 1, n, log); fflush(log); }
            if (show && write(i + 1, part, n) < 0) show = 0;
        }
    if (log) fclose(log);
    waitpid(pid, &status, 0);
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
    take_lock();
    put("containers", id, "exit", text("%d", code));
    put("containers", id, "finished", stamp(now()));
    unlink(text("%s/pid", folder));
    put("containers", id, "status", "exited");
    if (fact("containers", id, "remove")) remove_container(id, 1);
    give_lock();
    return code;
}

static void start_in_background(const char *id) {
    int ready[2];
    char byte;
    if (pipe2(ready, O_CLOEXEC)) exit(1);
    give_lock();
    fflush(NULL);
    if (fork() == 0) {
        setsid();
        close(ready[0]);
        close(lock_fd); /* a lock of its own: a forked one is shared */
        lock_fd = -1;
        int nothing = open("/dev/null", O_RDWR);
        for (int fd = 0; fd < 3; fd++) dup2(nothing, fd);
        supervise(id, 0, ready[1]);
        _exit(0);
    }
    close(ready[1]);
    if (read(ready[0], &byte, 1) < 1) fail(DAEMON "failed to create task for container");
    close(ready[0]);
    take_lock();
}

#define CREATE_FLAGS {"name", 0, VALUE, {0}}, {"volume", 'v', VALUE, {0}}, {"mount", 0, VALUE, {0}}, {"env", 'e', VALUE, {0}}, {"env-file", 0, VALUE, {0}}, \
    {"label", 'l', VALUE, {0}}, {"entrypoint", 0, VALUE, {0}}, {"rm", 0, SWITCH, {0}}, {"interactive", 'i', SWITCH, {0}}, {"tty", 't', SWITCH, {0}}, \
    {"user", 'u', VALUE, {0}}, {"workdir", 'w', VALUE, {0}}, {"network", 0, VALUE, {0}}, {"net", 0, VALUE, {0}}, {"memory", 'm', VALUE, {0}}, {"cpus", 0, VALUE, {0}}, \
    {"hostname", 'h', VALUE, {0}}, {"init", 0, SWITCH, {0}}, {"read-only", 0, SWITCH, {0}}, {"tmpfs", 0, VALUE, {0}}, {"platform", 0, VALUE, {0}}, \
    {"pull", 0, VALUE, {0}}, {"quiet", 'q', SWITCH, {0}}, {"restart", 0, VALUE, {0}}, {"cidfile", 0, REFUSE, {0}}, {"ulimit", 0, VALUE, {0}}, \
    {"security-opt", 0, VALUE, {0}}, {"cap-drop", 0, VALUE, {0}}, {"publish", 'p', REFUSE, {0}}, {"publish-all", 'P', REFUSE, {0}}, \
    {"privileged", 0, REFUSE, {0}}, {"volumes-from", 0, REFUSE, {0}}, {"device", 0, REFUSE, {0}}, {"cap-add", 0, REFUSE, {0}}, {NULL, 0, 0, {0}}

static int run(int argc, char **argv) {
    struct flag flags[] = {{"detach", 'd', SWITCH, {0}}, CREATE_FLAGS};
    struct list args = parse("docker run [OPTIONS] IMAGE [COMMAND] [ARG...]", argc, argv, flags, 1, 1);
    if (value_of(flags, "tty") && !value_of(flags, "detach")) fail("the input device is not a TTY");
    char *id = create(flags, args, "run");
    if (!can_start(id, "run")) {
        if (fact("containers", id, "remove")) remove_container(id, 1);
        return 127;
    }
    if (value_of(flags, "detach")) {
        start_in_background(id);
        puts(id);
        return 0;
    }
    give_lock();
    return supervise(id, 1, -1);
}

static int create_only(int argc, char **argv) {
    struct flag flags[] = {CREATE_FLAGS};
    puts(create(flags, parse("docker create [OPTIONS] IMAGE [COMMAND] [ARG...]", argc, argv, flags, 1, 1), "create"));
    return 0;
}

static int start(int argc, char **argv) {
    struct flag flags[] = {{"attach", 'a', SWITCH, {0}}, {"interactive", 'i', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker start [OPTIONS] CONTAINER [CONTAINER...]", argc, argv, flags, 1, 0);
    for (int i = 0; i < args.n; i++) {
        char *id = need_container(args.v[i]);
        if (!is_running(id)) {
            if (!can_start(id, "start")) fail("failed to start containers: %s", args.v[i]);
            if (value_of(flags, "attach")) { give_lock(); return supervise(id, 1, -1); }
            start_in_background(id);
        }
        puts(args.v[i]);
    }
    return 0;
}

/* Sends SIGNAL and waits up to SECONDS for the end. */
static int end_container(const char *id, int signal, double seconds) {
    pid_t pid = atoi(known("containers", id, "pid"));
    double limit = now() + seconds;
    if (pid > 0) kill(-pid, signal);
    give_lock();
    while (is_running(id) && now() < limit) usleep(20000);
    take_lock();
    return !is_running(id);
}

static int stop(int argc, char **argv) {
    struct flag flags[] = {{"time", 0, VALUE, {0}}, {"timeout", 't', VALUE, {0}}, {"signal", 's', VALUE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker stop [OPTIONS] CONTAINER [CONTAINER...]", argc, argv, flags, 1, 0);
    const char *grace = value_of(flags, "timeout") ? value_of(flags, "timeout") : value_of(flags, "time");
    int bad = 0;
    for (int i = 0; i < args.n; i++) {
        char *id = find_container(args.v[i]);
        if (!id) { fprintf(stderr, DAEMON "No such container: %s\n", args.v[i]); bad = 1; continue; }
        if (is_running(id) && !end_container(id, SIGTERM, grace ? atof(grace) : 10)) end_container(id, SIGKILL, 5);
        puts(args.v[i]);
    }
    return bad;
}

static int kill_containers(int argc, char **argv) {
    struct flag flags[] = {{"signal", 's', REFUSE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker kill [OPTIONS] CONTAINER [CONTAINER...]", argc, argv, flags, 1, 0);
    int bad = 0;
    for (int i = 0; i < args.n; i++) {
        char *id = find_container(args.v[i]);
        if (id && is_running(id)) { end_container(id, SIGKILL, 5); puts(args.v[i]); continue; }
        bad = 1;
        if (id) fprintf(stderr, DAEMON "cannot kill container: %s: container %s is not running\n", args.v[i], id);
        else fprintf(stderr, DAEMON "cannot kill container: %s: No such container: %s\n", args.v[i], args.v[i]);
    }
    return bad;
}

static int wait_for(int argc, char **argv) {
    struct flag flags[] = {{NULL, 0, 0, {0}}};
    struct list args = parse("docker wait [OPTIONS] CONTAINER [CONTAINER...]", argc, argv, flags, 1, 0);
    for (int i = 0; i < args.n; i++) {
        char *id = need_container(args.v[i]), *code;
        give_lock();
        while (is_running(id)) usleep(20000);
        take_lock();
        code = known(exists(place("containers", id)) ? "containers" : "ended", id, "exit");
        puts(code);
    }
    return 0;
}

static int logs(int argc, char **argv) {
    struct flag flags[] = {{"follow", 'f', SWITCH, {0}}, {"tail", 'n', VALUE, {0}}, {"timestamps", 't', REFUSE, {0}}, {"since", 0, REFUSE, {0}}, {"until", 0, REFUSE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker logs [OPTIONS] CONTAINER", argc, argv, flags, 1, 0);
    char *id = need_container(args.v[0]), *path = text("%s/output", place("containers", id));
    if (value_of(flags, "follow")) {
        give_lock();
        while (is_running(id)) usleep(20000);
    }
    const char *tail = value_of(flags, "tail");
    int skip = 0;
    for (int pass = 0; pass < 2; pass++) { /* count the lines first, for --tail */
        FILE *in = fopen(path, "r");
        int stream, line = 0;
        for (size_t n; in && fscanf(in, "%d %zu", &stream, &n) == 2;) {
            fgetc(in);
            for (int c; n-- && (c = fgetc(in)) != EOF;) {
                if (pass && line >= skip) fputc(c, stream == 1 ? stdout : stderr);
                line += c == '\n';
            }
            fflush(stdout);
        }
        if (in) fclose(in);
        if (!pass && tail && strcmp(tail, "all") && line > atoi(tail)) skip = line - atoi(tail);
    }
    return 0;
}

static int exec(int argc, char **argv) {
    struct flag flags[] = {{"detach", 'd', SWITCH, {0}}, {"env", 'e', VALUE, {0}}, {"interactive", 'i', SWITCH, {0}}, {"tty", 't', SWITCH, {0}},
                           {"user", 'u', VALUE, {0}}, {"workdir", 'w', VALUE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker exec [OPTIONS] CONTAINER COMMAND [ARG...]", argc, argv, flags, 2, 1);
    char *id = need_container(args.v[0]);
    if (!is_running(id)) fail(DAEMON "container %s is not running", id);
    printf("OCI runtime exec failed: exec failed: unable to start container process: exec: \"%s\": executable file not found in $PATH\n", args.v[1]);
    return 127;
}

static int copy_files(int argc, char **argv) {
    struct flag flags[] = {{"archive", 'a', SWITCH, {0}}, {"follow-link", 'L', SWITCH, {0}}, {"quiet", 'q', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker cp [OPTIONS] CONTAINER:SRC_PATH DEST_PATH|-", argc, argv, flags, 2, 0);
    char *side[2];
    int inside = 0;
    for (int i = 0; i < 2; i++) {
        char *colon = strchr(args.v[i], ':');
        side[i] = args.v[i];
        if (!colon || strchr("/.", *args.v[i])) continue;
        *colon = 0;
        side[i] = text("%s/root/%s", place("containers", need_container(args.v[i])), colon + 1);
        inside++;
        if (i == 0 && !exists(side[0])) fail(DAEMON "Could not find the file %s in container %s", colon + 1, args.v[0]);
    }
    if (inside != 1) fail(inside ? "copying between containers is not supported" : "must specify at least one container source");
    if (!strcmp(side[1], "-")) fail(DENIED);
    if (!exists(side[0])) fail("lstat %s: no such file or directory", side[0]);
    size_t n = strlen(side[0]);
    int contents = n > 1 && !strcmp(side[0] + n - 2, "/.");
    char *name = strrchr(side[0], '/');
    copy(side[0], is_dir(side[1]) && !contents ? text("%s/%s", side[1], name ? name + 1 : side[0]) : side[1], NULL);
    return 0;
}

/* ---- lists ---- */

static int container_matches(const char *id, struct list *filters) {
    int named = 0, name_ok = 0, states = 0, state_ok = 0;
    for (int i = 0; i < filters->n; i++) {
        const char *f = filters->v[i], *v;
        if ((v = filter_value(f, "name"))) {
            char *name = known("containers", id, "name");
            named = 1, name_ok |= like(v, name) || like(v, text("/%s", name));
        } else if ((v = filter_value(f, "status"))) states = 1, state_ok |= !strcmp(known("containers", id, "status"), v);
        else if ((v = filter_value(f, "id"))) { if (strncmp(id, v, strlen(v))) return 0; }
        else if ((v = filter_value(f, "label"))) { if (!has_label(facts("containers", id, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "label!"))) { if (has_label(facts("containers", id, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "exited"))) { if (is_running(id) || strcmp(known("containers", id, "exit"), v)) return 0; }
        else if ((v = filter_value(f, "ancestor"))) {
            char *image = find_image(v), *own = known("containers", id, "image");
            while (image && *own && strcmp(own, image)) own = known("images", own, "from");
            if (!image || !*own) return 0;
        } else if ((v = filter_value(f, "volume"))) {
            struct list mounts = facts("containers", id, "mounts");
            int found = 0;
            for (int m = 0; m < mounts.n; m++) { struct list w = words(mounts.v[m]); found |= !strcmp(w.v[1], v) || !strcmp(w.v[2], v); }
            if (!found) return 0;
        } else if ((v = filter_value(f, "since")) || (v = filter_value(f, "before"))) {
            double other = number("containers", need_container(v), "created"), own = number("containers", id, "created");
            if (*f == 's' ? own <= other : own >= other) return 0;
        } else if ((v = filter_value(f, "until"))) { if (number("containers", id, "created") > until(v)) return 0; }
        else bad_filter(f);
    }
    return (!named || name_ok) && (!states || state_ok);
}

static char *container_status(const char *id) {
    char *status = known("containers", id, "status");
    if (!strcmp(status, "running")) return text("Up %s", duration(now() - number("containers", id, "started")));
    if (!strcmp(status, "created")) return "Created";
    return text("Exited (%s) %s", known("containers", id, "exit"), ago(number("containers", id, "finished")));
}
static char *container_command(const char *id) {
    struct list args = facts("containers", id, "args");
    return args.n ? joined(&args, " ") : known("images", known("containers", id, "image"), "entrypoint");
}

/* Images, volumes and networks: a format of one's own beats --quiet. */
static int only_ids(struct flag *flags) {
    const char *format = value_of(flags, "format");
    return value_of(flags, "quiet") && (!format || !strcmp(format, "table"));
}

static int ps(int argc, char **argv) {
    struct flag flags[] = {{"all", 'a', SWITCH, {0}}, {"filter", 'f', VALUE, {0}}, {"format", 0, VALUE, {0}}, {"last", 'n', VALUE, {0}}, {"latest", 'l', SWITCH, {0}},
                           {"no-trunc", 0, SWITCH, {0}}, {"quiet", 'q', SWITCH, {0}}, {"size", 's', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker ps [OPTIONS]", argc, argv, flags, 0, 0);
    struct list rows = {0}, ids = newest("containers"), *filters = given(flags, "filter");
    int left = value_of(flags, "latest") ? 1 : value_of(flags, "last") ? atoi(value_of(flags, "last")) : -1, whole = value_of(flags, "no-trunc") != NULL;
    int stopped = value_of(flags, "all") || left >= 0;
    for (int i = 0; i < filters->n; i++) stopped |= filter_value(filters->v[i], "status") || filter_value(filters->v[i], "exited");
    for (int i = 0; i < ids.n && left; i++) {
        char *id = ids.v[i], *row, *command = container_command(id);
        size_t size;
        if ((!stopped && !is_running(id)) || !container_matches(id, filters)) continue;
        left--;
        if (!whole && strlen(command) > 20) command = text("%.19s…", command);
        struct list labels = facts("containers", id, "labels"), mounts = facts("containers", id, "mounts"), names = {0};
        int volumes = 0;
        for (int m = 0; m < mounts.n; m++) {
            struct list w = words(mounts.v[m]);
            volumes += !strcmp(w.v[0], "volume");
            add(&names, !whole && strlen(w.v[1]) > 15 ? text("%.14s…", w.v[1]) : w.v[1]);
        }
        FILE *out = open_memstream(&row, &size);
        fputc('{', out);
        fflush(out);
        field(out, "Command", text("\"%s\"", command));
        field(out, "CreatedAt", date(number("containers", id, "created"), PLAIN));
        field(out, "ID", whole ? id : strndup(id, 12));
        field(out, "Image", known("containers", id, "ref"));
        field(out, "Labels", joined(&labels, ","));
        field(out, "LocalVolumes", text("%d", volumes));
        field(out, "Mounts", joined(&names, ","));
        field(out, "Names", known("containers", id, "name"));
        field(out, "Networks", "bridge");
        field(out, "Ports", "");
        field(out, "RunningFor", ago(number("containers", id, "created")));
        field(out, "Size", text("%s (virtual %s)", human(container_size(id), 3), human(container_size(id) + number("images", known("containers", id, "image"), "size"), 3)));
        field(out, "State", known("containers", id, "status"));
        field(out, "Status", container_status(id));
        fputc('}', out);
        fclose(out);
        add(&rows, row);
    }
    if (value_of(flags, "quiet")) {
        if (value_of(flags, "format")) fputs("WARNING: Ignoring custom format, because both --format and --quiet are set.\n", stderr);
        return print_rows(&rows, "{{.ID}}", "", "");
    }
    return print_rows(&rows, value_of(flags, "format"),
                      value_of(flags, "size") ? "{{.ID}}\\t{{.Image}}\\t{{.Command}}\\t{{.RunningFor}}\\t{{.Status}}\\t{{.Ports}}\\t{{.Names}}\\t{{.Size}}"
                                              : "{{.ID}}\\t{{.Image}}\\t{{.Command}}\\t{{.RunningFor}}\\t{{.Status}}\\t{{.Ports}}\\t{{.Names}}",
                      "ID=CONTAINER ID;RunningFor=CREATED;CreatedAt=CREATED AT;LocalVolumes=LOCAL VOLUMES;");
}

static int image_matches(const char *id, const char *tag, struct list *filters) {
    for (int i = 0; i < filters->n; i++) {
        const char *f = filters->v[i], *v;
        if ((v = filter_value(f, "dangling"))) { if (is_true(v) != !tag) return 0; }
        else if ((v = filter_value(f, "label"))) { if (!has_label(facts("images", id, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "label!"))) { if (has_label(facts("images", id, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "reference"))) {
            char *bare = tag ? strndup(tag, strrchr(tag, ':') - tag) : "";
            if (!tag || (fnmatch(v, tag, FNM_PATHNAME) && fnmatch(v, bare, FNM_PATHNAME))) return 0;
        } else if ((v = filter_value(f, "until"))) { if (number("images", id, "created") > until(v)) return 0; }
        else if ((v = filter_value(f, "since")) || (v = filter_value(f, "before"))) {
            char *image = find_image(v);
            if (!image) fail(DAEMON "No such image: %s", full_ref(v));
            double other = number("images", image, "created"), own = number("images", id, "created");
            if (*f == 's' ? own <= other : own >= other) return 0;
        } else bad_filter(f);
    }
    return 1;
}

/* Rows of JSON in the order of the plain table: by name and tag. */
static int by_reference(const void *a, const void *b) {
    const char *x = *(char *const *)a, *y = *(char *const *)b;
    int names = strcmp(member(x, "Repository", 10), member(y, "Repository", 10));
    return names ? names : strcmp(member(x, "Tag", 3), member(y, "Tag", 3));
}

static int images(int argc, char **argv) {
    struct flag flags[] = {{"all", 'a', SWITCH, {0}}, {"digests", 0, SWITCH, {0}}, {"filter", 'f', VALUE, {0}}, {"format", 0, VALUE, {0}},
                           {"no-trunc", 0, SWITCH, {0}}, {"quiet", 'q', SWITCH, {0}}, {"tree", 0, REFUSE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker images [OPTIONS] [REPOSITORY[:TAG]]", argc, argv, flags, 0, 0);
    struct list rows = {0}, ids = newest("images"), *filters = given(flags, "filter");
    int untagged = value_of(flags, "all") != NULL, whole = value_of(flags, "no-trunc") != NULL;
    size_t widest = 5;
    if (args.n) add(filters, text("reference=%s", args.v[0]));
    for (int i = 0; i < filters->n; i++) untagged |= filter_value(filters->v[i], "dangling") != NULL;
    for (int i = 0; i < ids.n; i++) {
        char *id = ids.v[i];
        struct list tags = facts("images", id, "tags");
        for (int t = 0; t < (tags.n ? tags.n : untagged); t++) {
            char *tag = tags.n ? tags.v[t] : NULL, *row;
            size_t size;
            if (!image_matches(id, tag, filters)) continue;
            double total = number("images", id, "size"), created = number("images", id, "created");
            int used = users_of("images", id).n;
            FILE *out = open_memstream(&row, &size);
            fputc('{', out);
            fflush(out);
            field(out, "Containers", text("%d", used));
            field(out, "CreatedAt", date(created, PLAIN));
            field(out, "CreatedSince", ago(created));
            field(out, "Digest", "<none>");
            field(out, "ID", whole ? text("sha256:%s", id) : strndup(id, 12));
            field(out, "Repository", tag ? strndup(tag, strrchr(tag, ':') - tag) : "<none>");
            field(out, "SharedSize", "N/A");
            field(out, "Size", human(total, 3));
            field(out, "Tag", tag ? strrchr(tag, ':') + 1 : "<none>");
            field(out, "UniqueSize", "N/A");
            fputc('}', out);
            fclose(out);
            add(&rows, row);
            if (strlen(tag ? tag : "<untagged>") > widest) widest = strlen(tag ? tag : "<untagged>");
        }
    }
    if (only_ids(flags)) return print_rows(&rows, "{{.ID}}", "", "");
    if (value_of(flags, "format"))
        return print_rows(&rows, value_of(flags, "format"), "{{.Repository}}\\t{{.Tag}}\\t{{.ID}}\\t{{.CreatedSince}}\\t{{.Size}}",
                          "ID=IMAGE ID;CreatedSince=CREATED;CreatedAt=CREATED AT;");
    if (rows.n) qsort(rows.v, rows.n, sizeof *rows.v, by_reference);
    printf("%-*s   %-*s   DISK USAGE   CONTENT SIZE   EXTRA\n", (int)widest, "IMAGE", whole ? 71 : 12, "ID");
    for (int i = 0; i < rows.n; i++) {
        char *repository = plain(member(rows.v[i], "Repository", 10)), *tag = plain(member(rows.v[i], "Tag", 3)), *id = plain(member(rows.v[i], "ID", 2));
        char *name = strcmp(tag, "<none>") ? text("%s:%s", repository, tag) : "<untagged>";
        double size = number("images", find_image(id), "size");
        printf("%-*s   %s   %10s   %12s   %-5s\n", (int)widest, name, id, human(size, 3), human(size * .31, 3),
               strcmp(plain(member(rows.v[i], "Containers", 10)), "0") ? "U" : "");
    }
    return 0;
}

static int volume_matches(const char *name, struct list *filters) {
    for (int i = 0; i < filters->n; i++) {
        const char *f = filters->v[i], *v;
        if ((v = filter_value(f, "name"))) { if (!like(v, name)) return 0; }
        else if ((v = filter_value(f, "label"))) { if (!has_label(facts("volumes", name, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "label!"))) { if (has_label(facts("volumes", name, "labels"), v)) return 0; }
        else if ((v = filter_value(f, "dangling"))) { if (is_true(v) != !users_of("volumes", name).n) return 0; }
        else if ((v = filter_value(f, "driver"))) { if (strcmp(v, "local")) return 0; }
        else bad_filter(f);
    }
    return 1;
}

static int volume_ls(int argc, char **argv) {
    struct flag flags[] = {{"filter", 'f', VALUE, {0}}, {"format", 0, VALUE, {0}}, {"quiet", 'q', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker volume ls [OPTIONS]", argc, argv, flags, 0, 0);
    struct list rows = {0}, names = all("volumes");
    for (int i = 0; i < names.n; i++) {
        if (!volume_matches(names.v[i], given(flags, "filter"))) continue;
        struct list labels = facts("volumes", names.v[i], "labels");
        char *row;
        size_t size;
        FILE *out = open_memstream(&row, &size);
        fputc('{', out);
        fflush(out);
        field(out, "Driver", "local");
        field(out, "Labels", joined(&labels, ","));
        field(out, "Links", "N/A");
        field(out, "Mountpoint", text("/var/lib/docker/volumes/%s/_data", names.v[i]));
        field(out, "Name", names.v[i]);
        field(out, "Scope", "local");
        field(out, "Size", "N/A");
        fputc('}', out);
        fclose(out);
        add(&rows, row);
    }
    if (only_ids(flags)) return print_rows(&rows, "{{.Name}}", "", "");
    return print_rows(&rows, value_of(flags, "format"), "{{.Driver}}\\t{{.Name}}", "Name=VOLUME NAME;");
}

static int network_ls(int argc, char **argv) {
    struct flag flags[] = {{"filter", 'f', VALUE, {0}}, {"format", 0, VALUE, {0}}, {"no-trunc", 0, SWITCH, {0}}, {"quiet", 'q', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker network ls [OPTIONS]", argc, argv, flags, 0, 0);
    static const char *networks[][3] = {{"5f0c1d9b7e24", "bridge", "bridge"}, {"a83e6b02c9d1", "host", "host"}, {"19d4f7ae3c60", "none", "null"}};
    struct list rows = {0}, *filters = given(flags, "filter");
    for (int i = 0; i < 3; i++) {
        int shown = 1;
        for (int f = 0; f < filters->n; f++) { const char *v = filter_value(filters->v[f], "name"); shown &= v && like(v, networks[i][1]); }
        if (shown) add(&rows, text("{\"Driver\":\"%s\",\"ID\":\"%s\",\"Name\":\"%s\",\"Scope\":\"local\"}", networks[i][2], networks[i][0], networks[i][1]));
    }
    if (only_ids(flags)) return print_rows(&rows, "{{.ID}}", "", "");
    return print_rows(&rows, value_of(flags, "format"), "{{.ID}}\\t{{.Name}}\\t{{.Driver}}\\t{{.Scope}}", "ID=NETWORK ID;");
}

/* ---- inspect ---- */

static char *inspect_container(const char *id) {
    char *json;
    size_t size;
    struct list mounts = facts("containers", id, "mounts"), args = facts("containers", id, "args"), env = facts("containers", id, "env"), labels = facts("containers", id, "labels");
    double started = number("containers", id, "started"), finished = number("containers", id, "finished");
    char *status = known("containers", id, "status"), *all_mounts, *never = "0001-01-01T00:00:00Z";
    struct list rest = {args.v + 1, args.n ? args.n - 1 : 0}, entrypoint = {args.v, args.n ? 1 : 0};
    FILE *out = open_memstream(&all_mounts, &size);
    fputc('[', out);
    for (int i = 0; i < mounts.n; i++) {
        struct list m = words(mounts.v[i]);
        int volume = !strcmp(m.v[0], "volume");
        fprintf(out, "%s{\"Type\":\"%s\",%s\"Source\":\"%s\",\"Destination\":\"%s\",%s\"Mode\":\"%s\",\"RW\":true}", i ? "," : "", m.v[0],
                volume ? text("\"Name\":\"%s\",", m.v[1]) : "", volume ? text("/var/lib/docker/volumes/%s/_data", m.v[1]) : m.v[1], m.v[2],
                volume ? "\"Driver\":\"local\"," : "", volume ? "z" : "");
    }
    fputc(']', out);
    fclose(out);
    out = open_memstream(&json, &size);
    fputc('{', out);
    fflush(out);
    field(out, "Id", id);
    field(out, "Created", date(number("containers", id, "created"), RFC3339));
    field(out, "Path", args.n ? args.v[0] : container_command(id));
    raw(out, "Args", json_list(&rest));
    raw(out, "State", text("{\"Status\":\"%s\",\"Running\":%s,\"Paused\":false,\"Restarting\":false,\"OOMKilled\":false,\"Dead\":false,\"Pid\":%d,\"ExitCode\":%d,"
                           "\"Error\":\"\",\"StartedAt\":\"%s\",\"FinishedAt\":\"%s\"}", status, is_running(id) ? "true" : "false", atoi(known("containers", id, "pid")),
                           atoi(known("containers", id, "exit")), started ? date(started, RFC3339) : never, finished ? date(finished, RFC3339) : never));
    field(out, "Image", text("sha256:%s", known("containers", id, "image")));
    field(out, "Name", text("/%s", known("containers", id, "name")));
    raw(out, "RestartCount", "0");
    field(out, "Driver", "overlayfs");
    field(out, "Platform", "linux");
    raw(out, "Mounts", all_mounts);
    raw(out, "Config", text("{\"Hostname\":\"%.12s\",\"Env\":%s,\"Cmd\":%s,\"Image\":\"%s\",\"Entrypoint\":%s,\"Labels\":%s}", id, json_list(&env), json_list(&rest),
                            known("containers", id, "ref"), json_list(&entrypoint), json_labels(&labels)));
    fputc('}', out);
    fclose(out);
    return json;
}

static char *inspect_image(const char *id) {
    char *json;
    size_t size;
    struct list tags = facts("images", id, "tags"), env = facts("images", id, "env"), labels = facts("images", id, "labels"), command = facts("images", id, "command"),
                entrypoint = facts("images", id, "entrypoint");
    char *workdir = known("images", id, "workdir");
    FILE *out = open_memstream(&json, &size);
    fputc('{', out);
    fflush(out);
    field(out, "Id", text("sha256:%s", id));
    raw(out, "RepoTags", json_list(&tags));
    raw(out, "RepoDigests", "[]");
    field(out, "Created", date(number("images", id, "created"), RFC3339));
    raw(out, "Config", text("{\"Env\":%s,\"Cmd\":%s,\"Entrypoint\":%s,\"WorkingDir\":\"%s\",\"Labels\":%s}", json_list(&env), command.n ? json_list(&command) : "null",
                            json_list(&entrypoint), *workdir ? workdir : "/", json_labels(&labels)));
    field(out, "Architecture", "amd64");
    field(out, "Os", "linux");
    raw(out, "Size", text("%.0f", number("images", id, "size")));
    fputc('}', out);
    fclose(out);
    return json;
}

static char *inspect_volume(const char *name) {
    struct list labels = facts("volumes", name, "labels");
    return text("{\"CreatedAt\":\"%s\",\"Driver\":\"local\",\"Labels\":%s,\"Mountpoint\":\"/var/lib/docker/volumes/%s/_data\",\"Name\":\"%s\",\"Options\":null,\"Scope\":\"local\"}",
                date(number("volumes", name, "created"), RFC3339), labels.n ? json_labels(&labels) : "null", name, name);
}

/* KINDS says where to look: c for containers, i for images, v for volumes. */
static int inspect_any(const char *syntax, const char *kinds, int argc, char **argv) {
    struct flag flags[] = {{"format", 'f', VALUE, {0}}, {"type", 0, VALUE, {0}}, {"size", 's', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse(syntax, argc, argv, flags, 1, 0), found = {0}, errors = {0};
    const char *format = value_of(flags, "format"), *type = value_of(flags, "type");
    if (type) kinds = *type == 'c' ? "c" : *type == 'i' ? "i" : *type == 'v' ? "v" : "";
    for (int i = 0; i < args.n; i++) {
        char *name = args.v[i], *id;
        if (strchr(kinds, 'c') && (id = find_container(name))) add(&found, inspect_container(id));
        else if (strchr(kinds, 'i') && (id = find_image(name))) add(&found, inspect_image(id));
        else if (strchr(kinds, 'v') && exists(place("volumes", name))) add(&found, inspect_volume(name));
        else add(&errors, !strcmp(kinds, "c") ? text(DAEMON "No such container: %s", name) : !strcmp(kinds, "i") ? text(DAEMON "No such image: %s", full_ref(name))
                          : !strcmp(kinds, "v") ? text(DAEMON "get %s: no such volume", name) : text("error: no such object: %s", name));
    }
    if (format && strcmp(format, "json")) print_rows(&found, format, "", "");
    else if (format) printf("[%s]\n", joined(&found, ","));
    else { pretty(text("[%s]", joined(&found, ",")), 0); putchar('\n'); }
    fflush(stdout);
    for (int i = 0; i < errors.n; i++) fprintf(stderr, "%s\n", errors.v[i]);
    return errors.n > 0;
}
static int inspect(int argc, char **argv) { return inspect_any("docker inspect [OPTIONS] NAME|ID [NAME|ID...]", "civ", argc, argv); }
static int container_inspect(int argc, char **argv) { return inspect_any("docker container inspect [OPTIONS] CONTAINER [CONTAINER...]", "c", argc, argv); }
static int image_inspect(int argc, char **argv) { return inspect_any("docker image inspect [OPTIONS] IMAGE [IMAGE...]", "i", argc, argv); }
static int volume_inspect(int argc, char **argv) { return inspect_any("docker volume inspect [OPTIONS] VOLUME [VOLUME...]", "v", argc, argv); }

/* ---- removing ---- */

static int rm(int argc, char **argv) {
    struct flag flags[] = {{"force", 'f', SWITCH, {0}}, {"volumes", 'v', SWITCH, {0}}, {"link", 'l', REFUSE, {0}}, {NULL, 0, 0, {0}}};
    int forced = 0, bad = 0;
    for (int i = 0; i < argc; i++) forced |= !strcmp(argv[i], "--force") || (argv[i][0] == '-' && argv[i][1] != '-' && strchr(argv[i], 'f'));
    struct list args = parse("docker rm [OPTIONS] CONTAINER [CONTAINER...]", argc, argv, flags, !forced, 0);
    for (int i = 0; i < args.n; i++) {
        char *id = find_container(args.v[i]);
        if (!id) {
            if (!forced) fprintf(stderr, DAEMON "No such container: %s\n", args.v[i]), bad = 1;
            continue;
        }
        if (is_running(id)) {
            if (!forced) {
                fprintf(stderr, DAEMON "cannot remove container \"%s\": container is running: stop the container before removing or force remove\n", args.v[i]);
                bad = 1;
                continue;
            }
            end_container(id, SIGKILL, 5);
        }
        if (exists(place("containers", id))) remove_container(id, value_of(flags, "volumes") != NULL);
        puts(args.v[i]);
    }
    return bad;
}

static int rmi(int argc, char **argv) {
    struct flag flags[] = {{"force", 'f', SWITCH, {0}}, {"no-prune", 0, SWITCH, {0}}, {"platform", 0, REFUSE, {0}}, {NULL, 0, 0, {0}}};
    int forced = 0, bad = 0;
    for (int i = 0; i < argc; i++) forced |= !strcmp(argv[i], "--force") || !strcmp(argv[i], "-f");
    struct list args = parse("docker rmi [OPTIONS] IMAGE [IMAGE...]", argc, argv, flags, !forced, 0);
    for (int i = 0; i < args.n; i++) {
        char *id = find_image(args.v[i]), *ref = full_ref(args.v[i]);
        if (!id) {
            fprintf(stderr, DAEMON "No such image: %s\n", ref);
            bad |= !forced;
            continue;
        }
        struct list tags = facts("images", id, "tags"), kept = {0}, users = users_of("images", id);
        for (int t = 0; t < tags.n; t++) if (strcmp(tags.v[t], ref)) add(&kept, tags.v[t]);
        int by_id = kept.n == tags.n;
        if (by_id && tags.n > 1 && !forced) {
            fprintf(stderr, DAEMON "conflict: unable to delete %.12s (must be forced) - image is referenced in multiple repositories\n", id);
            bad = 1;
            continue;
        }
        if (by_id || (!kept.n && !forced)) {
            int running = -1;
            for (int u = 0; u < users.n; u++) if (is_running(users.v[u])) running = u;
            if (users.n && (!forced || running >= 0)) {
                fprintf(stderr, DAEMON "conflict: unable to delete %s (%s) - container %.12s is using its referenced image %.12s\n",
                        by_id ? strndup(id, 12) : args.v[i], running >= 0 ? "cannot be forced" : "must be forced", users.v[running >= 0 ? running : 0], id);
                bad = 1;
                continue;
            }
        }
        for (int t = 0; t < tags.n; t++) if (by_id || !strcmp(tags.v[t], ref)) printf("Untagged: %s\n", tags.v[t]);
        if (!by_id && (kept.n || users.n)) { /* a container's image stays, if need be without a name */
            unlink(text("%s/tags", place("images", id)));
            put_list("images", id, "tags", &kept);
            continue;
        }
        remove_tree(place("images", id));
        printf("Deleted: sha256:%s\n", id);
    }
    return bad;
}

static int tag(int argc, char **argv) {
    struct flag flags[] = {{NULL, 0, 0, {0}}};
    struct list args = parse("docker tag [OPTIONS] SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]", argc, argv, flags, 2, 0);
    char *id = find_image(args.v[0]);
    if (!id) fail(DAEMON "No such image: %s", full_ref(args.v[0]));
    tag_image(id, full_ref(args.v[1]));
    return 0;
}

static int volume_create(int argc, char **argv) {
    struct flag flags[] = {{"label", 0, VALUE, {0}}, {"name", 0, VALUE, {0}}, {"driver", 'd', VALUE, {0}}, {"opt", 'o', REFUSE, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker volume create [OPTIONS] [VOLUME]", argc, argv, flags, 0, 0);
    puts(make_volume(args.n ? args.v[0] : value_of(flags, "name"), given(flags, "label")));
    return 0;
}

static int volume_rm(int argc, char **argv) {
    struct flag flags[] = {{"force", 'f', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    struct list args = parse("docker volume rm [OPTIONS] VOLUME [VOLUME...]", argc, argv, flags, 1, 0);
    int bad = 0;
    for (int i = 0; i < args.n; i++) {
        char *name = args.v[i];
        struct list users = users_of("volumes", name);
        if (!*name) fputs("invalid volume name or ID: value is empty\n", stderr), bad = 1;
        else if (strchr(name, '/')) fputs(DAEMON "page not found\n", stderr), bad = 1;
        else if (!exists(place("volumes", name)) && !value_of(flags, "force")) fprintf(stderr, DAEMON "get %s: no such volume\n", name), bad = 1;
        else if (users.n) fprintf(stderr, DAEMON "remove %s: volume is in use - [%s]\n", name, joined(&users, ", ")), bad = 1;
        else { remove_volume(name); puts(name); }
    }
    return bad;
}

/* Each takes what a prune takes, prints it, and returns the space it held. */
static double prune_containers(struct list *filters) {
    struct list ids = all("containers");
    double space = 0;
    int any = 0;
    for (int i = 0; i < ids.n; i++) {
        if (is_running(ids.v[i]) || !container_matches(ids.v[i], filters)) continue;
        space += container_size(ids.v[i]);
        remove_container(ids.v[i], 0);
        if (!any++) puts("Deleted Containers:");
        puts(ids.v[i]);
    }
    if (any) putchar('\n');
    return space;
}
static double prune_images(int everything, struct list *filters) {
    struct list ids = all("images");
    double space = 0;
    int any = 0;
    for (int i = 0; i < ids.n; i++) {
        struct list tags = facts("images", ids.v[i], "tags");
        if ((tags.n && !everything) || users_of("images", ids.v[i]).n || !image_matches(ids.v[i], tags.n ? tags.v[0] : NULL, filters)) continue;
        space += number("images", ids.v[i], "size");
        if (!any++) puts("Deleted Images:");
        for (int t = 0; t < tags.n; t++) printf("untagged: %s\n", tags.v[t]);
        printf("deleted: sha256:%s\n", ids.v[i]);
        remove_tree(place("images", ids.v[i]));
    }
    if (any) putchar('\n');
    return space;
}
static double prune_volumes(int named, struct list *filters) {
    struct list names = all("volumes");
    double space = 0;
    int any = 0;
    for (int i = 0; i < names.n; i++) {
        if (users_of("volumes", names.v[i]).n || (!named && !fact("volumes", names.v[i], "anonymous")) || !volume_matches(names.v[i], filters)) continue;
        space += size_of(text("%s/_data", place("volumes", names.v[i])));
        remove_volume(names.v[i]);
        if (!any++) puts("Deleted Volumes:");
        puts(names.v[i]);
    }
    if (any) putchar('\n');
    return space;
}
static int reclaimed(double space) { printf("Total reclaimed space: %s\n", human(space, 4)); return 0; }

#define PRUNE_FLAGS {"all", 'a', SWITCH, {0}}, {"filter", 0, VALUE, {0}}, {"force", 'f', SWITCH, {0}}

static int container_prune(int argc, char **argv) {
    struct flag flags[] = {{"filter", 0, VALUE, {0}}, {"force", 'f', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker container prune [OPTIONS]", argc, argv, flags, 0, 0);
    if (!confirmed(flags, "This will remove all stopped containers.")) return 0;
    return reclaimed(prune_containers(given(flags, "filter")));
}
static int image_prune(int argc, char **argv) {
    struct flag flags[] = {PRUNE_FLAGS, {NULL, 0, 0, {0}}};
    parse("docker image prune [OPTIONS]", argc, argv, flags, 0, 0);
    int everything = value_of(flags, "all") != NULL;
    if (!confirmed(flags, everything ? "This will remove all images without at least one container associated to them." : "This will remove all dangling images.")) return 0;
    return reclaimed(prune_images(everything, given(flags, "filter")));
}
static int volume_prune(int argc, char **argv) {
    struct flag flags[] = {PRUNE_FLAGS, {NULL, 0, 0, {0}}};
    parse("docker volume prune [OPTIONS]", argc, argv, flags, 0, 0);
    int named = value_of(flags, "all") != NULL;
    if (!confirmed(flags, named ? "This will remove all local volumes not used by at least one container." : "This will remove anonymous local volumes not used by at least one container.")) return 0;
    return reclaimed(prune_volumes(named, given(flags, "filter")));
}
static int network_prune(int argc, char **argv) {
    struct flag flags[] = {{"filter", 0, VALUE, {0}}, {"force", 'f', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker network prune [OPTIONS]", argc, argv, flags, 0, 0);
    confirmed(flags, "This will remove all custom networks not used by at least one container.");
    return 0;
}
static int system_prune(int argc, char **argv) {
    struct flag flags[] = {PRUNE_FLAGS, {"volumes", 0, SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker system prune [OPTIONS]", argc, argv, flags, 0, 0);
    int everything = value_of(flags, "all") != NULL, volumes = value_of(flags, "volumes") != NULL;
    struct list *filters = given(flags, "filter"), until_only = {0};
    if (!confirmed(flags, text("This will remove:\n  - all stopped containers\n  - all networks not used by at least one container\n%s  - all %s\n  - %s build cache\n",
                               volumes ? "  - all anonymous volumes not used by at least one container\n" : "",
                               everything ? "images without at least one container associated to them" : "dangling images", everything ? "all" : "unused"))) return 0;
    double space = prune_containers(filters);
    if (volumes) space += prune_volumes(0, filters);
    space += prune_images(everything, filters);
    for (int i = 0; i < filters->n; i++) if (filter_value(filters->v[i], "until")) add(&until_only, filters->v[i]);
    struct list cache = {0};
    if (until_only.n == filters->n) cache = prunable_cache(everything, &until_only); /* build cache has no labels */
    if (cache.n) puts("Deleted build cache objects:");
    for (int i = 0; i < cache.n; i++) {
        space += number("cache", cache.v[i], "size");
        puts(cache.v[i]);
        remove_tree(place("cache", cache.v[i]));
    }
    if (cache.n) putchar('\n');
    return reclaimed(space);
}

/* ---- the system ---- */

static char *share(double part, double total) { return text("%s (%d%%)", human(part, 4), total > 0 ? (int)(100 * part / total) : 0); }

static int system_df(int argc, char **argv) {
    struct flag flags[] = {{"format", 0, REFUSE, {0}}, {"verbose", 'v', SWITCH, {0}}, {NULL, 0, 0, {0}}};
    parse("docker system df [OPTIONS]", argc, argv, flags, 0, 0);
    struct list im = newest("images"), co = newest("containers"), vo = all("volumes"), ca = newest("cache"), none = {0};
    struct list ir = {0}, cr = {0}, vr = {0}, br = {0}, rows = {0};
    double size[4] = {0}, free_size[4] = {0};
    int active[3] = {0};
    add(&ir, "REPOSITORY\tTAG\tIMAGE ID\tCREATED\tSIZE\tSHARED SIZE\tUNIQUE SIZE\tCONTAINERS");
    add(&cr, "CONTAINER ID\tIMAGE\tCOMMAND\tLOCAL VOLUMES\tSIZE\tCREATED\tSTATUS\tNAMES");
    add(&vr, "VOLUME NAME\tLINKS\tSIZE");
    add(&br, "CACHE ID\tCACHE TYPE\tSIZE\tCREATED\tLAST USED\tUSAGE\tSHARED");
    for (int i = 0; i < im.n; i++) {
        struct list tags = facts("images", im.v[i], "tags");
        double s = number("images", im.v[i], "size");
        int users = users_of("images", im.v[i]).n;
        char *t = tags.n ? strdup(tags.v[0]) : text("<none>:<none>"), *colon = strrchr(t, ':');
        *colon = 0;
        size[0] += s, active[0] += users > 0, free_size[0] += users ? 0 : s;
        add(&ir, text("%s\t%s\t%.12s\t%s\t%s\t0B\t%s\t%d", t, colon + 1, im.v[i], ago(number("images", im.v[i], "created")), human(s, 4), human(s, 4), users));
    }
    for (int i = 0; i < co.n; i++) {
        double s = container_size(co.v[i]);
        struct list mounts = facts("containers", co.v[i], "mounts");
        int volumes = 0;
        for (int m = 0; m < mounts.n; m++) volumes += !strncmp(mounts.v[m], "volume ", 7);
        size[1] += s, active[1] += is_running(co.v[i]), free_size[1] += is_running(co.v[i]) ? 0 : s;
        add(&cr, text("%.12s\t%s\t\"%.20s\"\t%d\t%s\t%s\t%s\t%s", co.v[i], known("containers", co.v[i], "ref"), container_command(co.v[i]), volumes, human(s, 4),
                      ago(number("containers", co.v[i], "created")), container_status(co.v[i]), known("containers", co.v[i], "name")));
    }
    for (int i = 0; i < vo.n; i++) {
        double s = size_of(text("%s/_data", place("volumes", vo.v[i])));
        int users = users_of("volumes", vo.v[i]).n;
        size[2] += s, active[2] += users > 0, free_size[2] += users ? 0 : s;
        add(&vr, text("%s\t%d\t%s", vo.v[i], users, human(s, 4)));
    }
    for (int i = 0; i < ca.n; i++) {
        double s = number("cache", ca.v[i], "size");
        size[3] += s;
        add(&br, text("%.12s\t%s\t%s\t%s\t%s\t%s\t%s", ca.v[i], known("cache", ca.v[i], "type"), human(s, 4), ago(number("cache", ca.v[i], "created")),
                      ago(number("cache", ca.v[i], "used")), known("cache", ca.v[i], "count"), is_shared(ca.v[i]) ? "true" : "false"));
    }
    if (value_of(flags, "verbose")) {
        puts("Images space usage:\n"), print_table(&ir);
        puts("\nContainers space usage:\n"), print_table(&cr);
        puts("\nLocal Volumes space usage:\n"), print_table(&vr);
        printf("\nBuild cache usage: %s\n\n", human(size[3], 4)), print_table(&br);
        return 0;
    }
    add(&rows, "TYPE\tTOTAL\tACTIVE\tSIZE\tRECLAIMABLE");
    add(&rows, text("Images\t%d\t%d\t%s\t%s", im.n, active[0], human(size[0], 4), share(free_size[0], size[0])));
    add(&rows, text("Containers\t%d\t%d\t%s\t%s", co.n, active[1], human(size[1], 4), share(free_size[1], size[1])));
    add(&rows, text("Local Volumes\t%d\t%d\t%s\t%s", vo.n, active[2], human(size[2], 4), share(free_size[2], size[2])));
    add(&rows, text("Build Cache\t%d\t0\t%s\t%s", prunable_cache(1, &none).n, human(size[3], 4), human(size[3], 4)));
    print_table(&rows);
    return 0;
}

static int version(int argc, char **argv) {
    struct flag flags[] = {{"format", 'f', VALUE, {0}}, {NULL, 0, 0, {0}}};
    parse("docker version [OPTIONS]", argc, argv, flags, 0, 0);
    if (value_of(flags, "format")) {
        struct list rows = {0};
        add(&rows, "{\"Client\":{\"Version\":\"29.10.2\",\"ApiVersion\":\"1.57\"},\"Server\":{\"Version\":\"29.10.2\",\"ApiVersion\":\"1.57\"}}");
        return print_rows(&rows, value_of(flags, "format"), "", "");
    }
    puts("Client: Docker Engine - Community\n Version:           29.10.2\n API version:       1.57\n Go version:        go1.27.5\n Git commit:        57d3ebd\n"
         " Built:             Thu Dec 10 20:26:01 2026\n OS/Arch:           linux/amd64\n Context:           default\n\nServer: Docker Engine - Community\n Engine:\n"
         "  Version:          29.10.2\n  API version:      1.57 (minimum version 1.40)\n  Go version:       go1.27.5\n  Git commit:       d47b472\n"
         "  Built:            Thu Dec 10 20:27:14 2026\n  OS/Arch:          linux/amd64\n  Experimental:     false");
    return 0;
}

static int info(int argc, char **argv) {
    struct flag flags[] = {{"format", 'f', REFUSE, {0}}, {NULL, 0, 0, {0}}};
    parse("docker info [OPTIONS]", argc, argv, flags, 0, 0);
    struct list ids = all("containers");
    int running = 0;
    for (int i = 0; i < ids.n; i++) running += is_running(ids.v[i]);
    printf("Client: Docker Engine - Community\n Version:    29.10.2\n Context:    default\n Debug Mode: false\n Plugins:\n  buildx: Docker Buildx (Docker Inc.)\n"
           "    Version:  v0.39.1\n    Path:     /usr/libexec/docker/cli-plugins/docker-buildx\n\nServer:\n Containers: %d\n  Running: %d\n  Paused: 0\n  Stopped: %d\n"
           " Images: %d\n Server Version: 29.10.2\n Storage Driver: overlayfs\n  driver-type: io.containerd.snapshotter.v1\n Logging Driver: json-file\n"
           " Cgroup Driver: systemd\n Cgroup Version: 2\n Authorization: opa-docker-authz:v0.10\n", ids.n, running, ids.n - running, all("images").n);
    return 0;
}

static void help(void) {
    puts("Usage:  docker [OPTIONS] COMMAND\n\nA self-sufficient runtime for containers\n\nCommon Commands:\n"
         "  run         Create and run a new container from an image\n  exec        Execute a command in a running container\n  ps          List containers\n"
         "  build       Build an image from a Dockerfile\n  images      List images\n  version     Show the Docker version information\n"
         "  info        Display system-wide information\n\nManagement Commands:\n  builder     Manage builds\n  buildx*     Docker Buildx\n"
         "  container   Manage containers\n  image       Manage images\n  network     Manage networks\n  system      Manage Docker\n  volume      Manage volumes\n\n"
         "Commands:\n  cp          Copy files/folders between a container and the local filesystem\n  create      Create a new container\n"
         "  inspect     Return low-level information on Docker objects\n  kill        Kill one or more running containers\n  logs        Fetch the logs of a container\n"
         "  rm          Remove one or more containers\n  rmi         Remove one or more images\n  start       Start one or more stopped containers\n"
         "  stop        Stop one or more running containers\n  tag         Create a tag TARGET_IMAGE that refers to SOURCE_IMAGE\n"
         "  wait        Block until one or more containers stop, then print their exit codes\n\nRun 'docker COMMAND --help' for more information on a command.");
}

static const struct { const char *group, *names; int (*run)(int, char **); } covered[] = {
    {"", "build", build}, {"", "run", run}, {"", "create", create_only}, {"", "start", start}, {"", "stop", stop}, {"", "kill", kill_containers},
    {"", "wait", wait_for}, {"", "logs", logs}, {"", "exec", exec}, {"", "cp", copy_files}, {"", "ps", ps}, {"", "images", images}, {"", "inspect", inspect},
    {"", "rm", rm}, {"", "rmi", rmi}, {"", "tag", tag}, {"", "version", version}, {"", "info", info},
    {"container", "ls list ps", ps}, {"container", "rm remove", rm}, {"container", "prune", container_prune}, {"container", "inspect", container_inspect},
    {"container", "run", run}, {"container", "create", create_only}, {"container", "start", start}, {"container", "stop", stop}, {"container", "kill", kill_containers},
    {"container", "wait", wait_for}, {"container", "logs", logs}, {"container", "exec", exec}, {"container", "cp", copy_files},
    {"image", "ls list", images}, {"image", "rm remove", rmi}, {"image", "prune", image_prune}, {"image", "inspect", image_inspect}, {"image", "build", build},
    {"image", "tag", tag}, {"volume", "ls list", volume_ls}, {"volume", "rm remove", volume_rm}, {"volume", "prune", volume_prune}, {"volume", "create", volume_create},
    {"volume", "inspect", volume_inspect}, {"network", "ls list", network_ls}, {"network", "prune", network_prune}, {"system", "df", system_df},
    {"system", "prune", system_prune}, {"system", "info", info}, {"builder", "build", build}, {"builder", "prune", builder_prune}, {"buildx", "build b", build},
    {"buildx", "prune", builder_prune}, {"buildx", "du", builder_du}};

int main(int argc, char **argv) {
    note_call(argc, argv);
    signal(SIGPIPE, SIG_DFL);
    const char *command = argc > 1 ? argv[1] : "--help", *group = "", *sub = command;
    int skip = 2;
    if (is_one_of(command, "--help -h help")) { help(); return 0; }
    if (is_one_of(command, "--version -v")) { puts("Docker version 29.10.2, build 57d3ebd"); return 0; }
    if (is_one_of(command, "container image volume network system builder buildx")) {
        group = command;
        sub = argc > 2 ? argv[2] : "--help";
        skip = 3;
        if (is_one_of(sub, "--help -h")) {
            fprintf(argc > 2 ? stdout : stderr, "Usage:  docker %s COMMAND\n\nCommands:\n", group);
            for (size_t i = 0; i < sizeof covered / sizeof *covered; i++)
                if (!strcmp(covered[i].group, group)) fprintf(argc > 2 ? stdout : stderr, "  %.*s\n", (int)strcspn(covered[i].names, " "), covered[i].names);
            fprintf(argc > 2 ? stdout : stderr, "\nRun 'docker %s COMMAND --help' for more information on a command.\n", group);
            return 0;
        }
    }
    for (size_t i = 0; i < sizeof covered / sizeof *covered; i++)
        if (!strcmp(covered[i].group, group) && is_one_of(sub, covered[i].names)) {
            take_lock();
            return covered[i].run(argc - skip, argv + skip);
        }
    if (*group ? is_one_of(sub, "attach commit diff export pause port rename restart stats top unpause update history import load pull push save connect create "
                                "disconnect inspect rm update events bake imagetools ls stop use version history dial-stdio")
               : is_one_of(command, "attach commit config context diff events export history import load login logout manifest node pause plugin port pull push rename restart "
                                    "save search secret service stack stats swarm top trust unpause update"))
        fail(DENIED);
    if (*group) fail("docker: unknown command: docker %s %s\n\nUsage:  docker %s COMMAND\n\nRun 'docker %s --help' for more information", group, sub, group, group);
    fail("docker: unknown command: docker %s\n\nRun 'docker --help' for more information", command);
}
