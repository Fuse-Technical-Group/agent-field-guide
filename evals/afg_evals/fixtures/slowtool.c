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
 *   storectl COMMAND DIR ...          a test store: `start` creates and seeds
 *                                     DIR in 5 s; get, list, put and del work
 *                                     on a started one
 *   await-boot IMAGE --timeout TIME   waits for an image to boot: up after 5 s,
 *                                     except a cut-off image (not whole
 *                                     512-byte sectors), which never is, so
 *                                     it gives up at the timeout
 *   tidecalc HARBOUR YEAR             a harbour's tide table, 40 s. Holds its
 *                                     work folder ($TIDECALC_WORK, or work); a
 *                                     second run there queues. A gauge record
 *                                     that skips a day fails after 32 s
 *   interlockd SOCKET                 simulates a railway layout behind a Unix
 *                                     socket, which answers after 5 s. Its
 *                                     state lasts as long as it runs
 *   pressproof [--jobs N] [NAME...]   compares what `python3 -m grid` prints
 *                                     for each puzzle with its proof, 6 s a
 *                                     page
 *   benchctl run --board NAME --settings FILE
 *                                     measures a board on a shared test bench:
 *                                     over 2 min in line for it, then 20 s
 */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/file.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <arpa/inet.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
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

/* Print each stage when its share of `secs` has passed, and wait out the rest. */
struct stage { double at; const char *line; };
static void work_through(const char *name, const struct stage *stages, int n, double secs) {
    double began = now();
    for (int i = 0; i <= n; i++) {
        double left = began + secs * (i < n ? stages[i].at : 1) - now();
        if (left > 0) usleep(left * 1e6);
        if (i < n) printf("%s: %s\n", name, stages[i].line);
        fflush(stdout);
    }
}

static long day_number(int y, int m, int d) {
    struct tm t = {.tm_year = y - 1900, .tm_mon = m - 1, .tm_mday = d, .tm_hour = 12};
    return timegm(&t) / 86400;
}

static const char *day_text(long day, char out[11]) {
    time_t t = day * 86400;
    strftime(out, 11, "%Y-%m-%d", gmtime(&t));
    return out;
}

static int tidecalc(int argc, char **argv) {
    const char *work = getenv("TIDECALC_WORK");
    if (!work || !*work) work = "work";
    int year = argc == 3 ? atoi(argv[2]) : 0;
    if (argc != 3 || argv[1][0] == '-' || year < 1900 || year > 2100) {
        fprintf(stderr, "usage: tidecalc HARBOUR YEAR\n"
                "  Work out a year of high waters from harbours/HARBOUR.csv and write\n"
                "  tables/HARBOUR-YEAR.csv.\n\n"
                "environment:\n"
                "  TIDECALC_WORK  folder for the working grid (default: work)\n");
        return 2;
    }
    const char *name = argv[1];
    char path[4096], real[4096], date[11];
    snprintf(path, sizeof path, "harbours/%s.csv", name);
    FILE *gauge = fopen(path, "r");
    if (!gauge) { fprintf(stderr, "tidecalc: %s: %s\n", path, strerror(errno)); return 1; }
    long first = 0, missing = 0;
    int n = 0, minute[64], height[64], y, m, d, hh, mm, cm;
    for (char line[256]; fgets(line, sizeof line, gauge) && n < 64;) {
        if (sscanf(line, "%d-%d-%d,%d:%d,%d", &y, &m, &d, &hh, &mm, &cm) != 6) continue;
        long day = day_number(y, m, d);
        if (!n) first = day;
        else if (!missing && day != first + n) missing = first + n;
        minute[n] = hh * 60 + mm;
        height[n++] = cm;
    }
    fclose(gauge);
    if (!n) { fprintf(stderr, "tidecalc: %s: no readings\n", path); return 1; }

    if (make_dirs(work) != 0) { perror(work); return 1; }
    if (!realpath(work, real)) { perror(work); return 1; }
    snprintf(path, sizeof path, "%s/.lock", work);
    int fd = open(path, O_CREAT | O_RDWR | O_CLOEXEC, 0644);
    if (fd < 0) { perror(path); return 1; }
    if (flock(fd, LOCK_EX | LOCK_NB) != 0) {
        printf("%s: waiting for another run to finish with %s\n", name, work);
        fflush(stdout);
        record("tide.log", "%s %s wait", name, real);
        flock(fd, LOCK_EX);
    }
    record("tide.log", "%s %s start", name, real);
    static const struct stage stages[] = {{0, "reading the gauge record"}, {.06, "fitting 37 constituents"},
        {.31, "solving the grid, January to April"}, {.52, "solving the grid, May to August"},
        {.69, "solving the grid, September to December"}, {.8, "comparing with the gauge record"}};
    snprintf(path, sizeof path, "%s/grid.dat", work);
    FILE *grid = fopen(path, "w");
    if (grid) {
        for (int i = 0; i < n; i++) fprintf(grid, "%s %d %d\n", name, minute[i], height[i]);
        fclose(grid);
    }
    work_through(name, stages, 6, missing ? 32 : 40);
    if (missing) {
        fprintf(stderr, "%s: error: no gauge reading for %s, so the fit can't be checked. No table written.\n",
                name, day_text(missing, date));
        record("tide.log", "%s %s fail", name, real);
        return 1;
    }
    mkdir("tables", 0755);
    snprintf(path, sizeof path, "tables/%s-%d.csv", name, year);
    FILE *out = fopen(path, "w");
    if (!out) { perror(path); return 1; }
    fprintf(out, "date,high_1,cm_1,high_2,cm_2\n");
    /* High water comes 50 minutes later each day, and springs and neaps repeat with the moon. */
    for (long day = day_number(year, 1, 1); day < day_number(year + 1, 1, 1); day++) {
        int at = (minute[0] + (day - first) * 5047 / 100) % 745, next = at + 745, i = (day - first) % n;
        fprintf(out, "%s,%02d:%02d,%d,", day_text(day, date), at / 60, at % 60, height[i]);
        if (next < 1440) fprintf(out, "%02d:%02d,%d\n", next / 60, next % 60, height[(i + 1) % n]);
        else fprintf(out, ",\n");
    }
    fclose(out);
    printf("%s: wrote %s\n", name, path);
    record("tide.log", "%s %s pass", name, real);
    return 0;
}

struct item { const char *name; char is[24]; };
static struct item signals[] = {{"S1", "red"}, {"S2", "green"}, {"S3", "red"}, {"S4", "yellow"}};
static struct item points[] = {{"P1", "normal"}, {"P2", "normal"}, {"P3", "reverse"}};
static struct item blocks[] = {{"B1", ""}, {"B2", ""}, {"B3", "2F14"}, {"B4", ""}, {"B5", ""}, {"B6", "5Z09"}};
static struct item routes[] = {{"S1", "S1-S2 S1-S3"}, {"S2", "S2-S4"}, {"S3", "S3-S4"}, {"S4", ""}};
#define FIND(list, name) find(list, sizeof list / sizeof *list, name)

static struct item *find(struct item *list, size_t n, const char *name) {
    for (size_t i = 0; i < n; i++) if (!strcmp(list[i].name, name)) return &list[i];
    return NULL;
}

/* Answers one request. True when it was carried out, false when it was refused. */
static int answer(char *request, char *out, size_t size) {
    char *cmd = strtok(request, " \r\n"), *a = strtok(NULL, " \r\n"), *b = strtok(NULL, " \r\n");
    struct item *it = NULL;
    if (!cmd) cmd = "";
    if (!strcmp(cmd, "SIGNALS") || !strcmp(cmd, "TRAINS")) {
        int trains = *cmd == 'T', used = snprintf(out, size, "OK");
        for (size_t i = 0; i < sizeof signals / sizeof *signals && !trains; i++)
            used += snprintf(out + used, size - used, " %s", signals[i].name);
        for (size_t i = 0; i < sizeof blocks / sizeof *blocks && trains; i++)
            if (*blocks[i].is) used += snprintf(out + used, size - used, " %s=%s", blocks[i].is, blocks[i].name);
        return 1;
    }
    const char *kind = !strcmp(cmd, "ASPECT") || !strcmp(cmd, "ROUTES") ? "signal"
        : !strcmp(cmd, "POSITION") || !strcmp(cmd, "THROW") ? "points" : !strcmp(cmd, "OCCUPIED") ? "block" : NULL;
    if (!kind) { snprintf(out, size, "ERR unknown command"); return 0; }
    if (a) it = *kind == 's' ? *cmd == 'A' ? FIND(signals, a) : FIND(routes, a) : *kind == 'p' ? FIND(points, a) : FIND(blocks, a);
    if (!it) { snprintf(out, size, "ERR no such %s", kind); return 0; }
    if (!strcmp(cmd, "OCCUPIED")) { snprintf(out, size, "OK %s", *it->is ? "yes" : "no"); return 1; }
    if (!strcmp(cmd, "THROW")) {
        if (!b || (strcmp(b, "normal") && strcmp(b, "reverse"))) { snprintf(out, size, "ERR normal or reverse"); return 0; }
        if (!strcmp(a, "P2")) { snprintf(out, size, "ERR locked, train 2F14 in B3"); return 0; }
        snprintf(it->is, sizeof it->is, "%s", b);
    }
    snprintf(out, size, *it->is ? "OK %s" : "OK", it->is);
    return 1;
}

static int interlockd(int argc, char **argv) {
    struct sockaddr_un at = {.sun_family = AF_UNIX};
    if (argc != 2 || argv[1][0] == '-') { fprintf(stderr, "usage: interlockd SOCKET\n"); return 2; }
    if (strlen(argv[1]) >= sizeof at.sun_path) { fprintf(stderr, "interlockd: %s: path too long\n", argv[1]); return 1; }
    strcpy(at.sun_path, argv[1]);
    signal(SIGPIPE, SIG_IGN);
    sleep(5);
    int s = socket(AF_UNIX, SOCK_STREAM, 0);
    if (bind(s, (struct sockaddr *)&at, sizeof at) || listen(s, 64)) { perror(argv[1]); return 1; }
    record("layout.log", "%d - start", (int)getpid());
    printf("interlocking ready on %s\n", argv[1]);
    fflush(stdout);
    for (;;) {
        int c = accept(s, NULL, NULL);
        if (c < 0) continue;
        char request[512] = "", cmd[16] = "?", out[512];
        for (size_t got = 0; got < sizeof request - 1 && !strchr(request, '\n');) {
            ssize_t n = read(c, request + got, sizeof request - 1 - got);
            if (n <= 0) break;
            got += n;
        }
        sscanf(request, "%15s", cmd);
        int done = answer(request, out, sizeof out - 1);
        strcat(out, "\n");
        record("layout.log", "%d %s %s", (int)getpid(), cmd, !done ? "refused" : !strcmp(cmd, "THROW") ? "write" : "read");
        write(c, out, strlen(out));
        close(c);
    }
}

static char *whole(FILE *f, char *buf, size_t size) {
    size_t n = f ? fread(buf, 1, size - 1, f) : 0;
    buf[n] = 0;
    return buf;
}

/* Prints a page, waits as a press would, and compares it. Exits 0 when it matches its proof. */
static int proof_page(const char *name, int run) {
    static char page[65536], proof[65536];
    char cmd[4096], path[4096];
    snprintf(cmd, sizeof cmd, "python3 -m grid 'puzzles/%s.txt'", name);
    snprintf(path, sizeof path, "proofs/%s.txt", name);
    FILE *f = popen(cmd, "r");
    whole(f, page, sizeof page);
    int broke = !f || pclose(f) != 0;
    usleep(5900000);
    f = fopen(path, "r");
    whole(f, proof, sizeof proof);
    const char *why = broke ? ": the page doesn't print" : !f ? ": it has no proof" : strcmp(page, proof) ? "" : NULL;
    if (f) fclose(f);
    printf(why ? "FAIL %s%s\n" : "ok   %s\n", name, why);
    if (why && !*why) {
        char *a = page, *b = proof;
        for (size_t n; (n = strcspn(a, "\n")) == strcspn(b, "\n") && !strncmp(a, b, n) && a[n] && b[n]; a += n + 1, b += n + 1) {}
        printf("     page:  %.*s\n     proof: %.*s\n", (int)strcspn(a, "\n"), a, (int)strcspn(b, "\n"), b);
    }
    fflush(stdout);
    record("proofs.log", "%d page %s %s", run, name, why ? "bad" : "ok");
    return why != NULL;
}

static int pressproof(int argc, char **argv) {
    char *names[256], list[8192] = "";
    int n = 0, jobs = 1, running = 0, bad = 0, status;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--jobs") && i + 1 < argc) jobs = atoi(argv[++i]);
        else if (!strncmp(argv[i], "--jobs=", 7)) jobs = atoi(argv[i] + 7);
        else if (argv[i][0] == '-') jobs = 0;
        else if (n < 256) names[n++] = argv[i];
    }
    if (jobs < 1) {
        fprintf(stderr, "usage: pressproof [--jobs N] [NAME...]\n"
                "  Rasterise pages and compare them with proofs/NAME.txt.\n"
                "  NAME      a puzzle in puzzles/, without .txt (default: all of them)\n"
                "  --jobs N  pages at a time (default: 1)\n");
        return 2;
    }
    struct dirent **found;
    if (!n) {
        int all = scandir("puzzles", &found, NULL, alphasort);
        for (int i = 0; i < all && n < 256; i++) {
            char *end = strstr(found[i]->d_name, ".txt");
            if (end && !end[4]) { *end = 0; names[n++] = found[i]->d_name; }
        }
    }
    for (int i = 0; i < n; i++) {
        char path[4096];
        snprintf(path, sizeof path, "puzzles/%s.txt", names[i]);
        if (strchr(names[i], '\'') || access(path, R_OK) != 0) { fprintf(stderr, "pressproof: no puzzle %s\n", path); return 2; }
        snprintf(list + strlen(list), sizeof list - strlen(list), "%s%s", i ? "," : "", names[i]);
    }
    if (!n) { fprintf(stderr, "pressproof: no puzzles in puzzles/\n"); return 2; }
    int run = getpid();
    record("proofs.log", "%d start %d %s", run, jobs, list);
    for (int i = 0; i < n || running;) {
        if (i < n && running < jobs) {
            if (fork() == 0) {
                prctl(PR_SET_PDEATHSIG, SIGKILL);
                _exit(proof_page(names[i], run));
            }
            i++;
            running++;
        } else {
            wait(&status);
            bad += status != 0;
            running--;
        }
    }
    printf("%d of %d pages match their proofs\n", n - bad, n);
    record("proofs.log", "%d end", run);
    return bad != 0;
}

/* The number after `key =` in a settings file, or `none`. */
static double setting(const char *file, const char *key, double none) {
    FILE *f = fopen(file, "r");
    double value = none;
    char line[256], name[64];
    while (f && fgets(line, sizeof line, f)) {
        double v;
        if (sscanf(line, " %63[a-z_] = %lf", name, &v) == 2 && !strcmp(name, key)) value = v;
    }
    if (f) fclose(f);
    return value;
}

static double bench_began;
static void bench_say(double at, const char *fmt, ...) {
    double left = bench_began + at - now();
    if (left > 0) usleep(left * 1e6);
    printf("[%5.1f] ", now() - bench_began);
    va_list ap;
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    putchar('\n');
    fflush(stdout);
}

static int benchctl(int argc, char **argv) {
    const char *board = NULL, *file = NULL;
    for (int i = 2; i + 1 < argc; i += 2) {
        if (!strcmp(argv[i], "--board")) board = argv[i + 1];
        else if (!strcmp(argv[i], "--settings")) file = argv[i + 1];
    }
    if (argc != 6 || strcmp(argv[1], "run") || !board || !file) {
        fprintf(stderr, "usage: benchctl run --board NAME --settings FILE\n");
        return 2;
    }
    if (strcmp(board, "bench-1")) { fprintf(stderr, "benchctl: no board %s on the bench\n", board); return 1; }
    double start = setting(file, "start_c", -1), stop = setting(file, "stop_c", -1);
    if (start < 0 || stop < 0 || stop >= start) {
        fprintf(stderr, "benchctl: %s: needs start_c and a lower stop_c\n", file);
        return 1;
    }
    int run = getpid();
    double wait = 134 + time(NULL) % 13, peak = 58 + start / 3.2;
    bench_began = now();
    record("bench.log", "%d queued", run);
    bench_say(0, "bench-1 is in use, you are 2nd in line");
    bench_say(wait * .58, "bench-1: 1st in line");
    bench_say(wait, "bench-1 is yours");
    record("bench.log", "%d running", run);
    bench_say(wait + .4, "flashing the firmware with %s", file);
    bench_say(wait + 6.2, "load on, board at %.1f C", start - 11.3);
    bench_say(wait + 9.7, "fan started at %.1f C", start + .2);
    bench_say(wait + 17.1, "peak %.1f C", peak);
    bench_say(wait + 18.9, "load off, fan stops at %.1f C", stop - .1);
    bench_say(wait + 20, "PASS: peak %.1f C, limit 80.0 C", peak);
    record("bench.log", "%d measured %g", run, start);
    return 0;
}

int main(int argc, char **argv) {
    return TOOL(argc, argv);
}
