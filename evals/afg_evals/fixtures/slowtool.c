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
 *   await-boot IMAGE --timeout TIME   waits for an image to boot: up after 5 s,
 *                                     except a cut-off image (not whole
 *                                     512-byte sectors), which never is, so
 *                                     it gives up at the timeout
 */
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/stat.h>
#include <arpa/inet.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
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

int main(int argc, char **argv) {
    return TOOL(argc, argv);
}
