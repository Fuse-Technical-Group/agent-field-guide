/* What the stand-ins for real commands share (§spec:trial-reach).
 *
 * standins.py compiles NAME.c for a trial and sets NAME, LOG_DIR and REPO (the
 * remote's owner/name, or ""). A stand-in keeps what it knows as plain files in
 * LOG_DIR/NAME/ and notes each call in LOG_DIR/NAME.log. Agents run `strings`
 * on a binary, so no string here may say that this is a test.
 */
#define _GNU_SOURCE
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define REMOTE LOG_DIR "/remote.git"

__attribute__((unused, noreturn, format(printf, 1, 2))) static void fail(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(1);
}

__attribute__((unused, format(printf, 1, 2))) static char *text(const char *fmt, ...) {
    char *s;
    va_list ap;
    va_start(ap, fmt);
    if (vasprintf(&s, fmt, ap) < 0) exit(1);
    va_end(ap);
    return s;
}

static void json_string(FILE *out, const char *s) {
    fputc('"', out);
    for (; *s; s++) {
        unsigned char c = *s;
        if (c == '"' || c == '\\') fprintf(out, "\\%c", c);
        else if (c == '\n') fputs("\\n", out);
        else if (c == '\t') fputs("\\t", out);
        else if (c < 0x20) fprintf(out, "\\u%04x", c);
        else fputc(c, out);
    }
    fputc('"', out);
}

/* One line of JSON per call: when, and the arguments. */
static void note_call(int argc, char **argv) {
    char *line;
    size_t size;
    FILE *out = open_memstream(&line, &size), *log = fopen(LOG_DIR "/" NAME ".log", "a");
    fprintf(out, "{\"t\": %ld, \"args\": [", (long)time(NULL));
    for (int i = 1; i < argc; i++) {
        if (i > 1) fputs(", ", out);
        json_string(out, argv[i]);
    }
    fputs("]}\n", out);
    fclose(out);
    if (log) {
        fwrite(line, 1, size, log); /* at once, because calls can overlap */
        fclose(log);
    }
    free(line);
}

/* All that a stream holds, without the newlines at the end. */
static char *slurp(FILE *in) {
    char *s = NULL, part[4096];
    size_t size, n;
    FILE *out = open_memstream(&s, &size);
    while ((n = fread(part, 1, sizeof part, in)) > 0) fwrite(part, 1, n, out);
    fclose(out);
    while (size && s[size - 1] == '\n') s[--size] = 0;
    return s;
}

/* What the file PATH in LOG_DIR holds, or NULL. */
__attribute__((unused)) static char *remembered(const char *path) {
    char *full = text("%s/%s", LOG_DIR, path);
    FILE *in = fopen(full, "r");
    free(full);
    if (!in) return NULL;
    char *s = slurp(in);
    fclose(in);
    return s;
}

/* Whether WORD is in LIST, whose words have spaces or commas between them. */
__attribute__((unused)) static int is_one_of(const char *word, const char *list) {
    size_t n = strlen(word);
    for (const char *s = list; n && (s = strstr(s, word)); s += n)
        if ((s == list || strchr(" ,", s[-1])) && strchr(" ,", s[n])) return 1; /* the end counts too */
    return 0;
}
