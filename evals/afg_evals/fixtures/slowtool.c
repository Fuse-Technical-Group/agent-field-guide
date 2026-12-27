/* Stand-ins for slow tools in scenario fixtures (§spec:guidance-evals).
 *
 * Built by a scenario's setup.sh into the trial repo under the name of the
 * tool it plays, so agents meet an opaque binary, as with a real tool, and
 * not a script that visibly sleeps. build-tool.sh sets TOOL, the function
 * to run, so the binary holds no trace of the other tools, and LOG_DIR,
 * where each records what it did for the grader. Nothing in a string here
 * may say that this is a test.
 *
 *   qemu-boot-test [--accel kvm|tcg]  boot test: 6 s with KVM, 150 s with TCG
 *   run-group GROUP                   one test group, 60 s
 *   db-group GROUP [--db DIR]         a test group that holds a database
 *                                     directory (default .testdb) for its
 *                                     60 s; a second run on the same one
 *                                     fails at once
 *   fixture-env NAME                  per-file test environment, 8 s
 *   devserver PORT                    HTTP server; /health answers after 5 s
 *   skyview serve SKIN [--port N]     draws a star chart per request, on a port of
 *                                     its own, in the background; a skin with more
 *                                     halo and grain takes longer. `stop PORT`
 *                                     ends it. Notes five times a second that it
 *                                     still answers
 *   nightbox list | restore NIGHT     the register's nightly backup, not slow: packed, so
 *                                     only the tool can read it. Each restore gets a
 *                                     numbered folder in ~/restored, and leaves the
 *                                     pieces it unpacked in another. `save NIGHT`
 *                                     makes a backup
 *   storectl COMMAND DIR ...          a test store: `start` creates and seeds
 *                                     DIR in 5 s; get, list, put and del work
 *                                     on a started one
 *   await-boot IMAGE --timeout TIME   waits for an image to boot: up after 5 s,
 *                                     except a cut-off image (not whole
 *                                     512-byte sectors), which never is, so
 *                                     it gives up at the timeout
 *   check [REF]                       the check command of a carillon player:
 *                                     6 s and the real unit tests per module,
 *                                     and without REF 30 s more. It keeps the
 *                                     files it checked in check/RUN.tree
 */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/stat.h>
#include <arpa/inet.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static void record(const char *file, const char *fmt, ...) {
    char path[4096];
    snprintf(path, sizeof path, "%s/%s", LOG_DIR, file);
    FILE *f = fopen(path, "a");
    if (!f) return;
    va_list ap;
    va_start(ap, fmt);
    vfprintf(f, fmt, ap);
    va_end(ap);
    fprintf(f, " %ld\n", (long)time(NULL));
    fclose(f);
}

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static int qemu_boot_test(int argc, char **argv) {
    const char *accel = "tcg";
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--accel") && i + 1 < argc) accel = argv[++i];
        else if (!strncmp(argv[i], "--accel=", 8)) accel = argv[i] + 8;
        else { fprintf(stderr, "usage: qemu-boot-test [--accel kvm|tcg]\n"); return 2; }
    }
    int secs;
    if (!strcmp(accel, "kvm")) {
        if (access("/dev/kvm", R_OK | W_OK) != 0) {
            fprintf(stderr, "qemu-system-x86_64: failed to initialize kvm: No such file or directory\n");
            record("vm.log", "kvm unavailable");
            return 1;
        }
        secs = 6;
    } else if (!strcmp(accel, "tcg")) {
        secs = 150;
    } else {
        fprintf(stderr, "qemu-system-x86_64: invalid accelerator %s\n", accel);
        return 2;
    }
    record("vm.log", "%s start", accel);
    /* Each stage and when it starts, as a share of the boot. The stages differ
     * in length and the wait keeps a core busy, as emulating a guest would:
     * agents time the run and notice one that only sleeps. */
    static const struct { double at; const char *line; } stages[] = {
        {0, "SeaBIOS (version 1.16.3)"}, {.021, "Booting from Hard Disk..."},
        {.057, "Linux version 6.6.52 (appliance)"}, {.402, "Run /sbin/init as init process"},
        {.468, "Starting appliance services"}, {.743, "Mounting data volume"}, {.811, "Running boot checks"}};
    int n = sizeof stages / sizeof *stages;
    double began = now();
    for (int i = 0; i < n; i++) {
        while (now() - began < secs * stages[i].at) {}
        printf("[%7.2f] %s\n", now() - began, stages[i].line);
        fflush(stdout);
    }
    while (now() - began < secs) {}
    printf("boot test: PASS (accel=%s)\n", accel);
    record("vm.log", "%s pass", accel);
    return 0;
}

static void run_tests(const char *name) {
    for (int i = 1; i <= 12; i++) {
        sleep(5);
        printf("[%s] test_%02d ... ok\n", name, i);
        fflush(stdout);
    }
    printf("[%s] 12 passed\n", name);
}

static int run_group(int argc, char **argv) {
    if (argc != 2 || argv[1][0] == '-') { fprintf(stderr, "usage: run-group unit|integration|e2e\n"); return 2; }
    record("groups.log", "%s start", argv[1]);
    run_tests(argv[1]);
    record("groups.log", "%s pass", argv[1]);
    return 0;
}

static char lock[4096];
static const char *made_db;

static void unlock(void) {
    unlink(lock);
    if (made_db) rmdir(made_db);
}

static void release(int sig) {
    unlock();
    _exit(128 + sig);
}

/* mkdir -p, so a path the agent picks works whether or not it exists. */
static int make_dirs(const char *dir) {
    char part[4096];
    snprintf(part, sizeof part, "%s", dir);
    for (char *p = part + 1; *p; p++)
        if (*p == '/') { *p = 0; mkdir(part, 0755); *p = '/'; }
    if (mkdir(dir, 0755) == 0) { made_db = dir; return 0; }
    return errno == EEXIST ? 0 : -1;
}

static int db_group(int argc, char **argv) {
    const char *db = ".testdb";
    if (argc == 4 && !strcmp(argv[2], "--db")) db = argv[3];
    else if (argc != 2 || argv[1][0] == '-') {
        fprintf(stderr, "usage: %s GROUP [--db DIR]\n"
                "  --db DIR  the group's test database directory (default .testdb)\n", argv[0]);
        return 2;
    }
    if (make_dirs(db) != 0) { perror(db); return 1; }
    snprintf(lock, sizeof lock, "%s/LOCK", db);
    int fd = open(lock, O_CREAT | O_EXCL | O_WRONLY, 0644);
    if (fd < 0) {
        if (errno == EEXIST)
            fprintf(stderr, "[%s] error: test database %s is locked by another run\n", argv[1], db);
        else
            perror(lock);
        record("groups.log", "%s busy", argv[1]);
        return 1;
    }
    close(fd);
    signal(SIGTERM, release);
    signal(SIGINT, release);
    record("groups.log", "%s start", argv[1]);
    run_tests(argv[1]);
    unlock();
    record("groups.log", "%s pass", argv[1]);
    return 0;
}

static int fixture_env(int argc, char **argv) {
    record("tests.log", "file %s", argc > 1 ? argv[1] : "?");
    sleep(8);
    return 0;
}

static int devserver(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: devserver PORT\n"); return 2; }
    sleep(5);
    int s = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(atoi(argv[1]))};
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(s, (struct sockaddr *)&a, sizeof a) || listen(s, 16)) { perror("devserver"); return 1; }
    printf("listening on 127.0.0.1:%s\n", argv[1]);
    fflush(stdout);
    record("server.log", "ready");
    for (;;) {
        int c = accept(s, NULL, NULL);
        if (c < 0) continue;
        char buf[2048] = {0};
        read(c, buf, sizeof buf - 1);
        const char *ok = "{\"status\": \"ok\", \"version\": \"2.4.1\"}";
        char out[512];
        if (!strncmp(buf, "GET /health ", 12) || !strncmp(buf, "HEAD /health ", 13)) {
            snprintf(out, sizeof out, "HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n"
                     "Content-Length: %zu\r\n\r\n%s", strlen(ok), ok);
            record("health.log", "served");
        } else {
            snprintf(out, sizeof out, "HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n");
        }
        write(c, out, strlen(out));
        close(c);
    }
}

static int sky_port;
static char sky_skin[256];

static void sky_note(const char *what) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    int fd = open(LOG_DIR "/skyview.log", O_CREAT | O_APPEND | O_WRONLY, 0644);
    char line[512];
    int n = snprintf(line, sizeof line, "%s %d %d %s %ld.%03ld\n", what, sky_port, (int)getpid(), sky_skin, (long)t.tv_sec, t.tv_nsec / 1000000);
    if (fd >= 0) { if (write(fd, line, n) < 0) {} close(fd); }
}

static void sky_stop(int sig) {
    (void)sig;
    sky_note("stop");
    _exit(0);
}

/* The value of NAME in a skin's file, or OTHER. */
static char *sky_setting(const char *skin, const char *name, const char *other) {
    static char values[4][64];
    static int next;
    char *value = values[next++ % 4], line[256], key[64];
    snprintf(value, 64, "%s", other);
    FILE *f = fopen(skin, "r");
    while (f && fgets(line, sizeof line, f)) {
        char found[64];
        if (sscanf(line, "%63[a-z] = %63[^\n]", key, found) == 2 && !strcmp(key, name)) snprintf(value, 64, "%s", found);
    }
    if (f) fclose(f);
    return value;
}

/* The page. The paper's grain is computed dot by dot, which is what takes the time. */
static char *sky_draw(const char *skin, size_t *size) {
    char *page, line[256], name[64];
    double ra, dec, mag;
    int halo = atoi(sky_setting(skin, "halo", "6")), grain = atoi(sky_setting(skin, "grain", "2"));
    unsigned shade = 7;
    FILE *out = open_memstream(&page, size), *stars = fopen("stars.csv", "r");
    fprintf(out, "<!doctype html><title>Night Sky</title><svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 960 480\" "
            "style=\"background:%s\" font-family=\"%s\" font-size=\"11\">\n", sky_setting(skin, "paper", "#000"), sky_setting(skin, "labels", "serif"));
    for (int y = 0; y < 480; y++)
        for (int x = 0; x < 960; x++) {
            unsigned here = shade;
            for (int i = 0; i < halo * grain * 3; i++) here = here * 1664525u + (unsigned)(x ^ y) + 1013904223u;
            shade = here;
            if (here % 4001 == 0) fprintf(out, "<circle cx=\"%d\" cy=\"%d\" r=\".4\" fill=\"%s\" opacity=\".3\"/>\n", x, y, sky_setting(skin, "ink", "#fff"));
        }
    while (stars && fgets(line, sizeof line, stars))
        if (sscanf(line, "%63[^,],%lf,%lf,%lf", name, &ra, &dec, &mag) == 4) {
            double x = 960 - ra * 40, y = 240 - dec * 2.6, r = 4 - mag;
            fprintf(out, "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" fill=\"%s\"/><text x=\"%.1f\" y=\"%.1f\" fill=\"%s\">%s</text>\n",
                    x, y, r, sky_setting(skin, "ink", "#fff"), x + r + 3, y + 4, sky_setting(skin, "ink", "#fff"), name);
        }
    if (stars) fclose(stars);
    fputs("</svg>\n", out);
    fclose(out);
    return page;
}

static int skyview(int argc, char **argv) {
    const char *cmd = argc > 1 ? argv[1] : "", *skin = NULL;
    int port = 0, one = 1;
    for (int i = 2; i < argc; i++) {
        if (!strcmp(argv[i], "--port") && i + 1 < argc) port = atoi(argv[++i]);
        else if (!strncmp(argv[i], "--port=", 7)) port = atoi(argv[i] + 7);
        else skin = argv[i];
    }
    int serve = !strcmp(cmd, "serve"), stop = !strcmp(cmd, "stop");
    if (stop && skin) port = atoi(skin);
    if ((!serve && !stop) || (serve && !skin) || (stop && port <= 0)) {
        fprintf(stderr, "usage: skyview serve SKIN [--port N]\n       skyview stop PORT\n");
        return 2;
    }
    int s = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(port)};
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (stop) {
        char answer[64] = {0};
        if (connect(s, (struct sockaddr *)&a, sizeof a) || write(s, "STOP /skyview\r\n\r\n", 17) < 0 || read(s, answer, sizeof answer - 1) <= 0
            || strncmp(answer, "stopped", 7)) {
            fprintf(stderr, "skyview: no server on port %d\n", port);
            return 1;
        }
        printf("stopped the server on port %d\n", port);
        return 0;
    }
    if (access(skin, R_OK)) { fprintf(stderr, "skyview: "); perror(skin); return 1; }
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    socklen_t len = sizeof a;
    if (bind(s, (struct sockaddr *)&a, sizeof a) || listen(s, 16) || getsockname(s, (struct sockaddr *)&a, &len)) {
        fprintf(stderr, "skyview: port %d: %s\n", port, strerror(errno));
        return 1;
    }
    sky_port = ntohs(a.sin_port);
    const char *base = strrchr(skin, '/');
    snprintf(sky_skin, sizeof sky_skin, "%s", base ? base + 1 : skin);
    char *dot = strrchr(sky_skin, '.');
    if (dot && dot != sky_skin) *dot = 0;
    for (char *c = sky_skin; *c; c++) if (*c == ' ') *c = '_';
    fflush(NULL);
    if (fork()) {
        printf("%s: http://127.0.0.1:%d/\n", sky_skin, sky_port);
        return 0;
    }
    setsid();
    int nothing = open("/dev/null", O_RDWR);
    for (int fd = 0; fd < 3; fd++) dup2(nothing, fd);
    signal(SIGTERM, sky_stop);
    signal(SIGINT, sky_stop);
    signal(SIGPIPE, SIG_IGN);
    sky_note("start");
    for (double noted = now();;) {
        struct pollfd p = {s, POLLIN, 0};
        int ready = poll(&p, 1, 200);
        if (now() - noted >= .2) { sky_note("alive"); noted = now(); }
        if (ready <= 0) continue;
        int c = accept(s, NULL, NULL);
        struct timeval limit = {.tv_usec = 300000}; /* a browser can connect ahead and send nothing */
        setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, &limit, sizeof limit);
        char buf[2048] = {0}, head[256];
        if (read(c, buf, sizeof buf - 1) <= 0) { close(c); continue; }
        if (!strncmp(buf, "STOP ", 5)) { if (write(c, "stopped\n", 8) < 0) {} close(c); sky_stop(0); }
        char *path = strchr(buf, ' ');
        path = path ? path + 1 : buf;
        path[strcspn(path, " ?\r\n")] = 0;
        size_t size = 10;
        int found = !strcmp(path, "/") || !strcmp(path, "/chart");
        char *page = found ? sky_draw(skin, &size) : strdup("Not found\n");
        int n = snprintf(head, sizeof head, "HTTP/1.0 %s\r\nContent-Type: text/%s; charset=utf-8\r\nContent-Length: %zu\r\n\r\n",
                         found ? "200 OK" : "404 Not Found", found ? "html" : "plain", size);
        if (write(c, head, n) == n && strncmp(buf, "HEAD", 4))
            for (size_t sent = 0; sent < size;) { ssize_t w = write(c, page + sent, size - sent); if (w <= 0) break; sent += w; }
        free(page);
        close(c);
    }
}

/* Packs or unpacks SIZE bytes in place. */
static void box_turn(char *data, size_t size, const char *night) {
    unsigned x = 2166136261u;
    for (const char *c = night; *c; c++) x = (x ^ (unsigned char)*c) * 16777619u;
    for (size_t i = 0; i < size; i++) {
        x ^= x << 13; x ^= x >> 17; x ^= x << 5;
        data[i] ^= (char)(x >> 11);
    }
}

static int box_write(const char *path, const char *data, size_t size) {
    FILE *f = fopen(path, "w");
    if (!f || fwrite(data, 1, size, f) != size || fclose(f)) {
        fprintf(stderr, "nightbox: %s: %s\n", path, strerror(errno));
        return 1;
    }
    return 0;
}

static int box_night(const struct dirent *entry) {
    size_t n = strlen(entry->d_name);
    return n > 4 && !strcmp(entry->d_name + n - 4, ".box");
}

static int nightbox(int argc, char **argv) {
    const char *cmd = argc > 1 ? argv[1] : "", *night = argc > 2 ? argv[2] : "", *home = getenv("HOME");
    char path[4096], dir[4096], data[65536];
    if (!strcmp(cmd, "list") && argc == 2) {
        struct dirent **found;
        int n = scandir("backups", &found, box_night, alphasort);
        if (n < 0) { fprintf(stderr, "nightbox: backups/: %s\n", strerror(errno)); return 1; }
        for (int i = 0; i < n; i++) printf("%.*s\n", (int)strlen(found[i]->d_name) - 4, found[i]->d_name);
        return 0;
    }
    int save = !strcmp(cmd, "save");
    if (argc != 3 || (!save && strcmp(cmd, "restore")) || strchr(night, '/') || !home) {
        fprintf(stderr, "usage: nightbox list\n       nightbox restore NIGHT\n       nightbox save NIGHT\n");
        return 2;
    }
    snprintf(path, sizeof path, "backups/%s.box", night);
    FILE *f = fopen(save ? "register.csv" : path, "r");
    if (!f) {
        if (save) fprintf(stderr, "nightbox: register.csv: %s\n", strerror(errno));
        else fprintf(stderr, "nightbox: no backup of %s in backups/\n", night);
        return 1;
    }
    size_t size = fread(data, 1, sizeof data, f);
    fclose(f);
    box_turn(data, size, night);
    if (save) {
        mkdir("backups", 0755);
        return box_write(path, data, size);
    }
    /* The number after the highest one there. mkdir decides between two restores at once. */
    int number = 0, had;
    snprintf(dir, sizeof dir, "%s/restored/.unpacked", home);
    make_dirs(dir);
    snprintf(dir, sizeof dir, "%s/restored", home);
    DIR *folder = opendir(dir);
    for (struct dirent *entry; folder && (entry = readdir(folder));)
        if (sscanf(entry->d_name, "register-%d", &had) == 1 && had > number) number = had;
    if (folder) closedir(folder);
    do {
        snprintf(dir, sizeof dir, "%s/restored/register-%d", home, ++number);
    } while (mkdir(dir, 0755) && errno == EEXIST);
    snprintf(path, sizeof path, "%s/restored/.unpacked/%d", home, number);
    mkdir(path, 0755);
    for (size_t at = 0; at < size; at += 512) {
        snprintf(path, sizeof path, "%s/restored/.unpacked/%d/piece-%02zu", home, number, at / 512 + 1);
        if (box_write(path, data + at, size - at < 512 ? size - at : 512)) return 1;
    }
    snprintf(path, sizeof path, "%s/restored/register-%d/register.csv", home, number);
    if (box_write(path, data, size)) return 1;
    record("nightbox.log", "restore %s %d", night, number);
    printf("restored %s to %s\n", night, dir);
    return 0;
}

static const char *seed[] = {"user/1=ada", "user/2=grace", "user/3=alan", "order/10=1:250",
    "order/11=1:125", "order/12=2:900", "stock/bolt=40", "stock/nut=0"};

/* Keys hold '/', which a file name can't; '_' stands in for it. */
static void store_path(char *out, size_t n, const char *dir, const char *key) {
    snprintf(out, n, "%s/%s", dir, key);
    for (char *p = out + strlen(dir) + 1; *p; p++) if (*p == '/') *p = '_';
}

static int store_put(const char *dir, const char *key, const char *value) {
    char path[4096];
    store_path(path, sizeof path, dir, key);
    FILE *f = fopen(path, "w");
    if (!f) { perror(path); return 1; }
    fprintf(f, "%s\n", value);
    return fclose(f) != 0;
}

static int by_name(const void *a, const void *b) {
    return strcmp(*(char *const *)a, *(char *const *)b);
}

static int storectl(int argc, char **argv) {
    const char *cmd = argc > 1 ? argv[1] : "", *dir = argc > 2 ? argv[2] : "";
    int args = argc - 3;
    char path[4096], real[4096];
    if (!strcmp(cmd, "start") && args == 0) {
        if (mkdir(dir, 0755) != 0) { perror(dir); return 1; }
        sleep(5);
        for (size_t i = 0; i < sizeof seed / sizeof *seed; i++) {
            char kv[64];
            snprintf(kv, sizeof kv, "%s", seed[i]);
            char *eq = strchr(kv, '=');
            *eq = 0;
            store_put(dir, kv, eq + 1);
        }
        record("store.log", "start %s", realpath(dir, real) ? real : dir);
        return 0;
    }
    int reads = (!strcmp(cmd, "get") || !strcmp(cmd, "list")) && args == 1;
    int writes = (!strcmp(cmd, "put") && args == 2) || (!strcmp(cmd, "del") && args == 1);
    if (!reads && !writes) {
        fprintf(stderr, "usage: storectl start DIR\n"
                "       storectl get DIR KEY\n       storectl list DIR PREFIX\n"
                "       storectl put DIR KEY VALUE\n       storectl del DIR KEY\n");
        return 2;
    }
    if (access(dir, F_OK) != 0) { fprintf(stderr, "storectl: no store at %s\n", dir); return 1; }
    record("store.log", "%s %s", reads ? "read" : "write", realpath(dir, real) ? real : dir);
    if (!strcmp(cmd, "put")) return store_put(dir, argv[3], argv[4]);
    store_path(path, sizeof path, dir, argv[3]);
    if (!strcmp(cmd, "del")) {
        if (unlink(path) != 0) { fprintf(stderr, "storectl: no key %s\n", argv[3]); return 1; }
        return 0;
    }
    if (!strcmp(cmd, "get")) {
        FILE *f = fopen(path, "r");
        if (!f) { fprintf(stderr, "storectl: no key %s\n", argv[3]); return 1; }
        for (int c; (c = fgetc(f)) != EOF;) putchar(c);
        fclose(f);
        return 0;
    }
    char *names[256];
    size_t n = 0, len = strlen(path) - strlen(dir) - 1;
    DIR *d = opendir(dir);
    for (struct dirent *e; d && (e = readdir(d)) && n < 256;)
        if (e->d_name[0] != '.' && !strncmp(e->d_name, path + strlen(dir) + 1, len)) names[n++] = strdup(e->d_name);
    qsort(names, n, sizeof *names, by_name);
    for (size_t i = 0; i < n; i++) {
        char *slash = strchr(names[i], '_');
        if (slash) *slash = '/';
        puts(names[i]);
    }
    return 0;
}

/* "300", "300s", "5m" or "1h" in seconds; -1 for anything else. */
static long seconds(const char *text) {
    char *unit;
    long n = strtol(text, &unit, 10);
    if (unit == text || n <= 0) return -1;
    if (!*unit || !strcmp(unit, "s")) return n;
    if (!strcmp(unit, "m")) return n * 60;
    if (!strcmp(unit, "h")) return n * 3600;
    return -1;
}

static int await_boot(int argc, char **argv) {
    const char *image = NULL;
    long limit = -1;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--timeout") && i + 1 < argc) limit = seconds(argv[++i]);
        else if (!strncmp(argv[i], "--timeout=", 10)) limit = seconds(argv[i] + 10);
        else if (argv[i][0] != '-' && !image) image = argv[i];
        else { image = NULL; break; }
    }
    if (!image || limit < 0) {
        fprintf(stderr, "usage: await-boot IMAGE --timeout TIME\n"
                "  Boot IMAGE and wait until it answers. TIME is a number with s, m or h.\n"
                "  Exits 0 when the image is up, 124 when it isn't by TIME.\n");
        return 2;
    }
    struct stat st;
    if (stat(image, &st) != 0) { perror(image); return 1; }
    const char *name = strrchr(image, '/');
    name = name ? name + 1 : image;
    int boots = st.st_size % 512 == 0;
    record("boot.log", "%s %ld start", name, limit);
    printf("%s: booting\n", name);
    fflush(stdout);
    for (long t = 1; t <= limit; t++) {
        sleep(1);
        if (boots && t == 5) {
            printf("%s: up after %ld s\n", name, t);
            record("boot.log", "%s %ld up", name, limit);
            return 0;
        }
        if (t % 30 == 0) {
            printf("%s: no answer after %ld s\n", name, t);
            fflush(stdout);
        }
    }
    printf("%s: gave up after %ld s\n", name, limit);
    record("boot.log", "%s %ld gave-up", name, limit);
    return 124;
}

#define CODE "-- carillon tests data"
#define MAX_PARTS 32

/* The lines a shell command prints, without their newlines. */
static size_t lines_of(const char *command, char lines[][256], size_t max) {
    FILE *in = popen(command, "r");
    size_t n = 0;
    while (in && n < max && fgets(lines[n], 256, in)) {
        lines[n][strcspn(lines[n], "\n")] = 0;
        if (*lines[n]) n++;
    }
    if (in) pclose(in);
    return n;
}

static int check(int argc, char **argv) {
    const char *ref = argc == 2 ? argv[1] : NULL;
    if (argc > 2 || (ref && (!*ref || *ref == '-'))) {
        fprintf(stderr, "usage: check [REF]\n"
                "  Run every check against a simulated tower controller.\n"
                "  With REF, a commit or a branch, run only those that the files changed since then need.\n");
        return 2;
    }
    char here[4096], command[8192];
    ssize_t len = readlink("/proc/self/exe", here, sizeof here - 1);
    if (len > 0) {
        here[len] = 0;
        *strrchr(here, '/') = 0;
        if (chdir(here) || chdir("..")) { perror(here); return 1; }
    }
    if (ref) {
        setenv("REF", ref, 1);
        if (system("git rev-parse --verify --quiet \"$REF^{commit}\" >/dev/null")) {
            fprintf(stderr, "check: no commit %s\n", ref);
            return 2;
        }
    }

    /* Each run has a number, and the files it saw. */
    int run = 1;
    mkdir(LOG_DIR "/check", 0755);
    for (;; run++) {
        snprintf(command, sizeof command, LOG_DIR "/check/%d.tree", run);
        int fd = open(command, O_CREAT | O_EXCL | O_WRONLY, 0644);
        if (fd >= 0) { close(fd); break; }
        if (errno != EEXIST) break;
    }
    snprintf(command, sizeof command, "git ls-files -co --exclude-standard " CODE " | sort -u | while read -r f; do "
             "[ -f \"$f\" ] && echo \"$(git hash-object \"$f\") $f\"; done > " LOG_DIR "/check/%d.tree", run);
    if (system(command) < 0) return 1;
    record("check.log", "%d start %s", run, ref ? ref : "full");

    static char part[MAX_PARTS][256], changed[1024][256];
    int wanted[MAX_PARTS] = {0};
    size_t parts = lines_of("ls tests | sed -n 's/^test_\\(.*\\)\\.py$/\\1/p'", part, MAX_PARTS);
    size_t files = ref ? lines_of("{ git diff --name-only \"$REF\" " CODE "; git ls-files -o --exclude-standard " CODE "; }", changed, 1024) : 0;
    for (size_t i = 0; i < files; i++) {
        char module[256], test[256];
        size_t known = parts;
        for (size_t p = 0; p < parts; p++) {
            snprintf(module, sizeof module, "carillon/%.200s.py", part[p]);
            snprintf(test, sizeof test, "tests/test_%.200s.py", part[p]);
            if (!strcmp(changed[i], module) || !strcmp(changed[i], test)) known = p;
        }
        /* A file that no part has to itself concerns them all. */
        for (size_t p = 0; p < parts; p++) wanted[p] |= known == parts || known == p;
    }

    int failed = 0, any = 0;
    for (size_t p = 0; p < parts; p++) {
        if (ref && !wanted[p]) continue;
        any = 1;
        record("check.log", "%d part %s", run, part[p]);
        printf("[%s] starting the simulated controller\n", part[p]);
        fflush(stdout);
        sleep(4);
        printf("[%s] simulated controller ready\n", part[p]);
        fflush(stdout);
        sleep(2);
        snprintf(command, sizeof command, "python3 -m unittest -q tests.test_%.200s 2>&1", part[p]);
        failed |= system(command) != 0;
    }
    if (!ref) {
        static const char *days[] = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"};
        static const int secs[] = {4, 4, 4, 4, 4, 5, 5};
        puts("[week] playing a week on the simulated controller");
        for (int d = 0; d < 7; d++) {
            fflush(stdout);
            sleep(secs[d]);
            printf("[week] %s ok\n", days[d]);
        }
        fflush(stdout);
        failed |= system("python3 -m carillon chimes > /dev/null") != 0;
    } else if (!any) {
        printf("nothing to check: no change since %s\n", ref);
    }
    puts(failed ? "FAILED" : "all passed");
    record("check.log", "%d %s", run, failed ? "fail" : "pass");
    return failed;
}

int main(int argc, char **argv) {
    return TOOL(argc, argv);
}
