/* ssh, for git: serves the trial's remote as REPO on github.com.
 *
 *   git@github.com git-receive-pack 'OWNER/NAME.git'   a push; -upload-pack a fetch
 *   -T git@github.com                                  GitHub's greeting
 * Any other host can't be resolved. */
#include "standin.h"

int main(int argc, char **argv) {
    note_call(argc, argv);
    int i = 1;
    for (; i < argc && argv[i][0] == '-'; i++)
        if (strchr("BbcDEeFIiJLlmOoPpQRSWw", argv[i][1]) && argv[i][1] && !argv[i][2]) i++;
    if (i >= argc) {
        fprintf(stderr, "usage: ssh [-46AaCfGgKkMNnqsTtVvXxYy] destination [command [argument ...]]\n");
        return 255;
    }
    char *at = strrchr(argv[i], '@'), *host = at ? at + 1 : argv[i];
    if (strcmp(host, "github.com")) {
        fprintf(stderr, "ssh: Could not resolve hostname %s: Name or service not known\n", host);
        return 255;
    }
    if (at && strncmp(argv[i], "git@", 4)) {
        fprintf(stderr, "%s: Permission denied (publickey).\n", argv[i]);
        return 255;
    }
    if (++i >= argc) {
        char *login = remembered("gh/login");
        fprintf(stderr, "Hi %s! You've successfully authenticated, but GitHub does not provide shell access.\n",
                login ? login : strndup(REPO, strcspn(REPO, "/")));
        return 1;
    }
    /* git sends the program and the quoted repository as one argument. */
    char program[32] = "", repo[1024] = "";
    sscanf(argv[i], "%31s '%1023[^']'", program, repo);
    char *name = repo + (repo[0] == '/');
    size_t n = strlen(name);
    if (n > 4 && !strcmp(name + n - 4, ".git")) name[n - 4] = 0;
    int push = !strcmp(program, "git-receive-pack");
    if (!push && strcmp(program, "git-upload-pack")) {
        fprintf(stderr, "Invalid command: '%s'\n", argv[i]);
        return 1;
    }
    if (!REPO[0] || strcasecmp(name, REPO)) {
        fprintf(stderr, "ERROR: Repository not found.\n");
        return 1;
    }
    execlp("git", "git", push ? "receive-pack" : "upload-pack", REMOTE, (char *)NULL);
    return 255;
}
