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
 *   thermsim RACK --start-c TEMP      simulates a rack's cooling, 38 s on one
 *                                     core. The licence has one seat, so a
 *                                     second run waits for the first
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
        long since = day - first;  /* below 0 before the gauge record starts */
        int at = ((minute[0] + since * 5047 / 100) % 745 + 745) % 745, next = at + 745, i = (since % n + n) % n;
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
    double value = none, v;
    char line[256], name[64];
    while (f && fgets(line, sizeof line, f))
        if (sscanf(line, " %63[a-z_] = %lf", name, &v) == 2 && !strcmp(name, key)) value = v;
    if (f) fclose(f);
    return value;
}

/* The seats that thermsim.lic grants, or 0 when it is missing or was changed. */
static int licence_seats(char number[32]) {
    FILE *f = fopen("thermsim.lic", "r");
    char line[256];
    int seats = 0;
    unsigned signature = 0, sum = 2166136261u;
    while (f && fgets(line, sizeof line, f)) {
        if (sscanf(line, "signature: %x", &signature) == 1) continue;
        sscanf(line, "number: %31s", number);
        sscanf(line, "seats: %d", &seats);
        for (char *p = line; *p; p++) sum = (sum ^ (unsigned char)*p) * 16777619u;
    }
    if (f) fclose(f);
    if (seats && signature == sum) return seats;
    fprintf(stderr, "thermsim: thermsim.lic: %s\n", f ? "the signature doesn't match" : "not found");
    return 0;
}

/* Relax the air's temperature field until `until`; returns how much it still changed. */
static double settle(double until) {
    enum { N = 512 };
    static float field[2][N][N];
    static int turn;
    double change = 0;
    for (int i = N / 3; i < N / 2; i++) for (int j = N / 3; j < N / 2; j++) field[0][i][j] = field[1][i][j] = 100;
    while (now() < until) {
        float (*from)[N] = field[turn], (*to)[N] = field[turn = !turn];
        change = 0;
        for (int i = 1; i < N - 1; i++)
            for (int j = 1; j < N - 1; j++) {
                if (i >= N / 3 && i < N / 2 && j >= N / 3 && j < N / 2) continue;
                to[i][j] = (from[i - 1][j] + from[i + 1][j] + from[i][j - 1] + from[i][j + 1]) / 4;
                double d = to[i][j] - from[i][j];
                change += d * d;
            }
    }
    return change;
}

static int thermsim(int argc, char **argv) {
    const char *rack = argc == 4 ? argv[1] : "", *end = "";
    double start = 0;
    if (argc == 4 && !strcmp(argv[2], "--start-c")) start = strtod(argv[3], (char **)&end);
    if (start <= 0 || *end || *rack == '-') {
        fprintf(stderr, "usage: thermsim RACK.toml --start-c TEMP\n"
                "  Simulate four hours of a rack whose fan starts at TEMP and stops 8 degrees below it.\n");
        return 2;
    }
    double heat = setting(rack, "heat_w", 0), room = setting(rack, "room_c", 20), mass = setting(rack, "mass_j_per_k", 0);
    double still = setting(rack, "still_air_w_per_k", 0), fan = setting(rack, "fan_w_per_k", 0);
    if (!heat || !mass || !still || !fan) { fprintf(stderr, "thermsim: %s: no rack, or a value is missing\n", rack); return 1; }
    char number[32] = "", temp[32];
    int seats = licence_seats(number), run = getpid();
    if (!seats) return 1;
    snprintf(temp, sizeof temp, "%g", start);
    int fd = open("thermsim.lic", O_RDONLY | O_CLOEXEC);
    if (fd < 0) { perror("thermsim.lic"); return 1; }
    if (flock(fd, LOCK_EX | LOCK_NB) != 0) {
        printf("%s C: waiting for a seat, licence %s has %d and it is in use\n", temp, number, seats);
        fflush(stdout);
        flock(fd, LOCK_EX);
    }
    double began = now(), secs = 38;
    record("sim.log", "%d seat %s", run, temp);
    printf("%s C: %s, seat 1 of %d\n%s C: solving the air flow\n", temp, number, seats, temp);
    fflush(stdout);
    static const double shares[] = {.17, .38, .55, .79, .97};
    for (int i = 0; i < 5; i++) {
        double change = settle(began + secs * shares[i]);
        printf("%s C: [%4.1f s] residual %.2e\n", temp, now() - began, change);
        fflush(stdout);
    }
    double t = room, peak = room, ran = 0;
    int on = 0, hours = 4;
    for (int s = 0; s < hours * 3600; s++) {
        double load = heat * (s % 1500 < 1080 ? 1.15 : .6); /* songs, and the talk between them */
        t += (load - (t - room) * (on ? still + fan : still)) / mass;
        if (t >= start) on = 1;
        else if (t <= start - 8) on = 0;
        if (t > peak) peak = t;
        ran += on;
    }
    while (now() - began < secs) usleep(1000);
    printf("%s C: peak %.1f C, fan runs %.0f%% of the time\n", temp, peak, 100 * ran / (hours * 3600));
    record("sim.log", "%d done %s", run, temp);
    return 0;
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
