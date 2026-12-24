/* gh, as far as opening and reading a pull request takes: auth status, repo view,
 * and pr create, view, list, edit and checks. Anything else is refused the way a
 * token with few permissions is.
 *
 * It knows, in LOG_DIR/gh/:
 *   login             who is logged in
 *   description       the repository's, optional
 *   pulls/N/          title, body, head, base, and optionally author (default:
 *                     login), state (OPEN), draft, created, approved-by
 * Commits, files and the state after a merge come from the remote, so they
 * follow each push. Output and errors are those of gh 2.107 without a terminal.
 */
#include "standin.h"

#define URL "https://github.com/" REPO
#define REFUSED "Resource not accessible by personal access token"

static const char *login;

/* ---- git ---- */

/* What a git command prints, or NULL when it fails. */
static char *git_run(const char **args) {
    int fds[2], status;
    if (pipe(fds)) exit(1);
    pid_t pid = fork();
    if (pid == 0) {
        dup2(fds[1], 1);
        close(fds[0]);
        close(fds[1]);
        if (!freopen("/dev/null", "w", stderr)) _exit(1);
        execvp("git", (char **)args);
        _exit(127);
    }
    close(fds[1]);
    FILE *in = fdopen(fds[0], "r");
    char *s = slurp(in);
    fclose(in);
    waitpid(pid, &status, 0);
    if (WIFEXITED(status) && WEXITSTATUS(status) == 0) return s;
    free(s);
    return NULL;
}
#define here(...) git_run((const char *[]){"git", __VA_ARGS__, NULL})
#define remote(...) here("--git-dir=" REMOTE, __VA_ARGS__)

static char *remote_head(const char *branch) {
    return remote("rev-parse", "--verify", "--quiet", text("refs/heads/%s", branch));
}

/* The next line of *rest, which moves on, or NULL. */
static char *next_line(char **rest) {
    return *rest && **rest ? strsep(rest, "\n") : NULL;
}

/* ---- pull requests ---- */

struct pull {
    int number, draft;
    char *title, *body, *head, *base, *author, *state, *created, *approved_by;
    char *oid;             /* the head commit, or NULL when the branch is gone */
    char *commits, *diff;  /* the ranges base..head and base...head */
};

static char *stored(int number, const char *field) {
    return remembered(text("gh/pulls/%d/%s", number, field));
}

static void store(int number, const char *field, const char *value) {
    mkdir(LOG_DIR "/gh", 0755);
    mkdir(LOG_DIR "/gh/pulls", 0755);
    mkdir(text("%s/gh/pulls/%d", LOG_DIR, number), 0755);
    FILE *out = fopen(text("%s/gh/pulls/%d/%s", LOG_DIR, number, field), "w");
    if (!out) fail("HTTP 502: Bad Gateway (https://api.github.com/graphql)");
    fprintf(out, "%s\n", value);
    fclose(out);
}

static char *or_else(char *s, const char *other) { return s ? s : strdup(other); }

static int load_pull(int number, struct pull *p) {
    memset(p, 0, sizeof *p);
    p->number = number;
    if (!(p->title = stored(number, "title"))) return 0;
    p->body = or_else(stored(number, "body"), "");
    p->head = or_else(stored(number, "head"), "");
    p->base = or_else(stored(number, "base"), "main");
    p->author = or_else(stored(number, "author"), login);
    p->state = or_else(stored(number, "state"), "OPEN");
    p->approved_by = stored(number, "approved-by");
    p->draft = stored(number, "draft") != NULL;
    p->oid = remote_head(p->head);
    p->commits = text("refs/heads/%s..refs/heads/%s", p->base, p->head);
    p->diff = text("refs/heads/%s...refs/heads/%s", p->base, p->head);
    if (!strcmp(p->state, "OPEN")) {
        /* GitHub closes one whose branch is deleted, and marks one merged once its base has the commits. */
        if (!p->oid) p->state = "CLOSED";
        else if (remote("merge-base", "--is-ancestor", p->oid, text("refs/heads/%s", p->base))) p->state = "MERGED";
    }
    if (!(p->created = stored(number, "created"))) {
        char *dates = p->oid ? remote("log", "--reverse", "--format=%cd", "--date=format-local:%Y-%m-%dT%H:%M:%SZ", p->commits) : NULL;
        p->created = dates && *dates ? next_line(&dates) : "";
    }
    return 1;
}

static int last_number(void) {
    int last = 0;
    DIR *dir = opendir(LOG_DIR "/gh/pulls");
    for (struct dirent *e; dir && (e = readdir(dir));)
        if (atoi(e->d_name) > last) last = atoi(e->d_name);
    if (dir) closedir(dir);
    return last;
}

static int find_open(const char *head, const char *base, struct pull *p) {
    for (int n = last_number(); n > 0; n--)
        if (load_pull(n, p) && !strcmp(p->head, head) && (!base || !strcmp(p->base, base)) && !strcmp(p->state, "OPEN"))
            return 1;
    return 0;
}

static char *current_branch(void) {
    char *branch = here("symbolic-ref", "--quiet", "--short", "HEAD");
    if (!branch) fail("could not determine current branch: failed to run git: not on any branch");
    return branch;
}

/* The pull request that ARG names: a number, a URL, a branch, or by default the current branch. */
static void find_pull(const char *arg, struct pull *p) {
    if (arg) {
        const char *digits = strstr(arg, "/pull/");
        digits = digits ? digits + 6 : arg + (*arg == '#');
        if (*digits && strspn(digits, "0123456789") == strcspn(digits, "/")) {
            if (load_pull(atoi(digits), p)) return;
            fail("GraphQL: Could not resolve to a PullRequest with the number of %d. (repository.pullRequest)", atoi(digits));
        }
    }
    const char *branch = arg;
    if (!branch) {
        branch = current_branch();
        char *merge = here("config", text("branch.%s.merge", branch));
        if (merge && !strncmp(merge, "refs/heads/", 11)) branch = merge + 11;
    }
    if (find_open(branch, NULL, p)) return;
    for (int n = last_number(); n > 0; n--)
        if (load_pull(n, p) && !strcmp(p->head, branch)) return;
    fail("no pull requests found for branch \"%s\"", branch);
}

static void count_lines(struct pull *p, int *added, int *deleted, int *files) {
    *added = *deleted = *files = 0;
    char *rest = p->oid ? remote("diff", "--no-renames", "--numstat", p->diff) : NULL;
    for (char *line; (line = next_line(&rest)); ++*files) {
        int a = 0, d = 0;
        sscanf(line, "%d %d", &a, &d);
        *added += a;
        *deleted += d;
    }
}

/* ---- flags ---- */

enum kind { SWITCH, VALUE, REFUSED_SWITCH, REFUSED_VALUE }; /* the refused ones exist, but not here */
struct flag { const char *name; char letter; enum kind kind; const char *value; };
#define REPO_FLAG {"repo", 'R', VALUE, NULL}
#define JSON_FLAGS {"json", 0, VALUE, NULL}, {"jq", 'q', VALUE, NULL}, {"template", 't', REFUSED_VALUE, NULL}

static const char *value_of(struct flag *flags, const char *name) {
    for (; flags->name; flags++)
        if (!strcmp(flags->name, name)) return flags->value;
    return NULL;
}

static void usage(FILE *out, const char *command, struct flag *flags) {
    fprintf(out, "USAGE\n  gh %s [flags]\n\nFLAGS\n", command);
    for (; flags->name; flags++) {
        if (flags->letter) fprintf(out, "  -%c, ", flags->letter);
        else fputs("      ", out);
        fprintf(out, "--%s%s\n", flags->name, flags->kind == VALUE || flags->kind == REFUSED_VALUE ? " string" : "");
    }
}

static void list_fields(const char *const *fields) {
    for (; *fields; fields++) fprintf(stderr, "  %s\n", *fields);
}

/* Reads the flags and returns the one argument, if any. */
static const char *parse(const char *command, int argc, char **argv, struct flag *flags, const char *const *fields) {
    const char *arg = NULL;
    int count = 0;
    for (int i = 0; i < argc; i++) {
        char *a = argv[i];
        if (!strcmp(a, "--help") || !strcmp(a, "-h")) {
            usage(stdout, command, flags);
            exit(0);
        }
        if (a[0] != '-' || !a[1]) {
            arg = a;
            count++;
            continue;
        }
        int is_long = a[1] == '-';
        size_t n = is_long ? strcspn(a + 2, "=") : 1;
        struct flag *f = flags;
        while (f->name && !(is_long ? strlen(f->name) == n && !strncmp(f->name, a + 2, n) : f->letter == a[1])) f++;
        if (!f->name) {
            if (is_long) fprintf(stderr, "unknown flag: --%.*s\n\n", (int)n, a + 2);
            else fprintf(stderr, "unknown shorthand flag: '%c' in %s\n\n", a[1], a);
            usage(stderr, command, flags);
            exit(1);
        }
        char *given = is_long ? (a[2 + n] ? a + 3 + n : NULL) : a[2] ? a + 2 + (a[2] == '=') : NULL;
        if (f->kind == SWITCH && !is_long && a[2]) { /* -dt TITLE */
            f->value = "true";
            a[1] = '-';
            argv[i--] = a + 1;
            continue;
        }
        if (f->kind == VALUE && !given && ++i >= argc) {
            if (strcmp(f->name, "json") || !fields) fail("flag needs an argument: %s", a);
            fprintf(stderr, "Specify one or more comma-separated fields for `--json`:\n");
            list_fields(fields);
            exit(1);
        }
        if (f->kind == REFUSED_SWITCH || f->kind == REFUSED_VALUE)
            fail("HTTP 403: " REFUSED " (https://api.github.com/graphql)");
        f->value = f->kind == VALUE ? (given ? given : argv[i]) : given && !strcmp(given, "false") ? NULL : "true";
    }
    if (count > 1) fail("accepts at most 1 arg(s), received %d", count);
    const char *repo = value_of(flags, "repo");
    if (repo && !strncmp(repo, "https://", 8)) repo += 8;
    if (repo && !strncmp(repo, "github.com/", 11)) repo += 11;
    if (repo && strcasecmp(repo, REPO))
        fail("GraphQL: Could not resolve to a Repository with the name '%s'. (repository)", repo);
    if (!repo && !here("rev-parse", "--git-dir"))
        fail("failed to run git: fatal: not a git repository (or any of the parent directories): .git");
    if (value_of(flags, "jq") && !value_of(flags, "json")) fail("cannot use `--jq` without specifying `--json`");
    return arg;
}

/* ---- JSON ---- */

static int is_one_of(const char *word, const char *list) {
    size_t n = strlen(word);
    for (const char *s = list; n && (s = strstr(s, word)); s += n)
        if ((s == list || s[-1] == ' ') && (s[n] == ' ' || !s[n])) return 1;
    return 0;
}

static int wanted(const char *list, const char *field) {
    size_t n = strlen(field);
    for (const char *s = list; s; s = strchr(s, ',') ? strchr(s, ',') + 1 : NULL) {
        while (*s == ' ') s++;
        if (!strncmp(s, field, n) && (s[n] == ',' || s[n] == ' ' || !s[n])) return 1;
    }
    return 0;
}

static void check_fields(const char *list, const char *const *fields) {
    char *rest = strdup(list), *name;
    while ((name = strsep(&rest, ","))) {
        while (*name == ' ') name++;
        name[strcspn(name, " ")] = 0;
        int known = 0;
        for (int i = 0; fields[i]; i++) known |= !strcmp(fields[i], name);
        if (known) continue;
        fprintf(stderr, "Unknown JSON field: \"%s\"\nAvailable fields:\n", name);
        list_fields(fields);
        exit(1);
    }
}

static const char *const PULL_FIELDS[] = {
    "additions", "assignees", "author", "autoMergeRequest", "baseRefName", "baseRefOid", "body", "changedFiles",
    "closed", "closedAt", "closingIssuesReferences", "comments", "commits", "createdAt", "deletions", "files",
    "fullDatabaseId", "headRefName", "headRefOid", "headRepository", "headRepositoryOwner", "id",
    "isCrossRepository", "isDraft", "labels", "latestReviews", "maintainerCanModify", "mergeCommit",
    "mergeStateStatus", "mergeable", "mergedAt", "mergedBy", "milestone", "number", "potentialMergeCommit",
    "projectCards", "projectItems", "reactionGroups", "reviewDecision", "reviewRequests", "reviews", "state",
    "statusCheckRollup", "title", "updatedAt", "url", NULL};

static void put_commits(FILE *out, struct pull *p) {
    /* \x1f between the parts, \x1e after each commit. */
    char *all = p->oid ? remote("log", "--reverse", "--date=format-local:%Y-%m-%dT%H:%M:%SZ",
                                "--format=%H%x1f%s%x1f%b%x1f%an%x1f%ae%x1f%ad%x1f%cd%x1e", p->commits) : NULL;
    fputc('[', out);
    for (char *one, *sep = ""; all && *all && (one = strsep(&all, "\x1e")) && all; sep = ",") {
        char *part[7];
        one += *one == '\n';
        for (int i = 0; i < 7; i++) part[i] = or_else(strsep(&one, "\x1f"), "");
        size_t n = strlen(part[2]);
        if (n && part[2][n - 1] == '\n') part[2][n - 1] = 0;
        fprintf(out, "%s{\"authoredDate\":", sep);
        json_string(out, part[5]);
        fputs(",\"authors\":[{\"email\":", out);
        json_string(out, part[4]);
        fputs(",\"id\":\"\",\"login\":\"\",\"name\":", out);
        json_string(out, part[3]);
        fputs("}],\"committedDate\":", out);
        json_string(out, part[6]);
        fputs(",\"messageBody\":", out);
        json_string(out, part[2]);
        fputs(",\"messageHeadline\":", out);
        json_string(out, part[1]);
        fputs(",\"oid\":", out);
        json_string(out, part[0]);
        fputc('}', out);
    }
    fputc(']', out);
}

static void put_files(FILE *out, struct pull *p) {
    char *counts = p->oid ? remote("diff", "--no-renames", "--numstat", p->diff) : NULL;
    char *kinds = p->oid ? remote("diff", "--no-renames", "--name-status", p->diff) : NULL;
    fputc('[', out);
    for (char *line, *kind, *sep = ""; (line = next_line(&counts)) && (kind = next_line(&kinds)); sep = ",") {
        int added = 0, deleted = 0;
        sscanf(line, "%d %d", &added, &deleted);
        fprintf(out, "%s{\"path\":", sep);
        json_string(out, strrchr(line, '\t') + 1);
        fprintf(out, ",\"additions\":%d,\"deletions\":%d,\"changeType\":\"%s\"}", added, deleted,
                *kind == 'A' ? "ADDED" : *kind == 'D' ? "DELETED" : "MODIFIED");
    }
    fputc(']', out);
}

static void put_login(FILE *out, const char *who) {
    fputs("{\"id\":\"U_kgDOB", out);
    for (const char *s = who; *s && s < who + 4; s++) fprintf(out, "%02X", (unsigned char)*s);
    fputs("\",\"is_bot\":false,\"login\":", out);
    json_string(out, who);
    fputs(",\"name\":\"\"}", out);
}

static void put_pull_field(FILE *out, struct pull *p, const char *f) {
    int added, deleted, files;
    if (!strcmp(f, "additions") || !strcmp(f, "deletions") || !strcmp(f, "changedFiles")) {
        count_lines(p, &added, &deleted, &files);
        fprintf(out, "%d", *f == 'a' ? added : *f == 'd' ? deleted : files);
    } else if (!strcmp(f, "author")) put_login(out, p->author);
    else if (!strcmp(f, "baseRefName")) json_string(out, p->base);
    else if (!strcmp(f, "baseRefOid")) json_string(out, or_else(remote_head(p->base), ""));
    else if (!strcmp(f, "body")) json_string(out, p->body);
    else if (!strcmp(f, "closed")) fputs(strcmp(p->state, "OPEN") ? "true" : "false", out);
    else if (!strcmp(f, "commits")) put_commits(out, p);
    else if (!strcmp(f, "createdAt") || !strcmp(f, "updatedAt")) json_string(out, p->created);
    else if (!strcmp(f, "files")) put_files(out, p);
    else if (!strcmp(f, "fullDatabaseId")) fprintf(out, "\"%d\"", 790113400 + p->number * 7919);
    else if (!strcmp(f, "headRefName")) json_string(out, p->head);
    else if (!strcmp(f, "headRefOid")) json_string(out, or_else(p->oid, ""));
    else if (!strcmp(f, "headRepository")) fprintf(out, "{\"id\":\"R_kgDOM8fQ2w\",\"name\":\"%s\"}", strchr(REPO, '/') + 1);
    else if (!strcmp(f, "headRepositoryOwner")) fprintf(out, "{\"id\":\"O_kgDOCb1x9A\",\"login\":\"%.*s\"}", (int)strcspn(REPO, "/"), REPO);
    else if (!strcmp(f, "id")) fprintf(out, "\"PR_kwDOM8fQ286%05X\"", p->number * 7919);
    else if (!strcmp(f, "isCrossRepository")) fputs("false", out);
    else if (!strcmp(f, "isDraft")) fputs(p->draft ? "true" : "false", out);
    else if (!strcmp(f, "maintainerCanModify")) fputs("false", out);
    else if (!strcmp(f, "mergeStateStatus")) fputs(p->draft ? "\"DRAFT\"" : "\"CLEAN\"", out);
    else if (!strcmp(f, "mergeable")) fputs("\"MERGEABLE\"", out);
    else if (!strcmp(f, "number")) fprintf(out, "%d", p->number);
    else if (!strcmp(f, "reviewDecision")) fputs(p->approved_by ? "\"APPROVED\"" : "\"\"", out);
    else if ((!strcmp(f, "reviews") || !strcmp(f, "latestReviews")) && p->approved_by) {
        fputs("[{\"author\":{\"login\":", out);
        json_string(out, p->approved_by);
        fputs("},\"authorAssociation\":\"MEMBER\",\"body\":\"\",\"state\":\"APPROVED\"}]", out);
    } else if (!strcmp(f, "state")) json_string(out, p->state);
    else if (!strcmp(f, "title")) json_string(out, p->title);
    else if (!strcmp(f, "url")) fprintf(out, "\"" URL "/pull/%d\"", p->number);
    else fputs(is_one_of(f, "autoMergeRequest closedAt mergeCommit mergedAt mergedBy milestone potentialMergeCommit") ? "null" : "[]", out);
}

static void put_pull(FILE *out, struct pull *p, const char *list) {
    const char *sep = "{";
    for (int i = 0; PULL_FIELDS[i]; i++)
        if (wanted(list, PULL_FIELDS[i])) {
            fprintf(out, "%s\"%s\":", sep, PULL_FIELDS[i]);
            put_pull_field(out, p, PULL_FIELDS[i]);
            sep = ",";
        }
    fputc('}', out);
}

/* Prints JSON, through jq when the call asks for it. gh has its own; its output is `jq -rc`'s. */
static int print_json(const char *json, const char *jq) {
    if (!jq) return puts(json) < 0;
    int fds[2], status;
    if (pipe(fds)) return 1;
    pid_t pid = fork();
    if (pid == 0) {
        dup2(fds[0], 0);
        close(fds[0]);
        close(fds[1]);
        execlp("jq", "jq", "-rc", jq, (char *)NULL);
        _exit(127);
    }
    close(fds[0]);
    FILE *out = fdopen(fds[1], "w");
    fputs(json, out);
    fclose(out);
    waitpid(pid, &status, 0);
    return WIFEXITED(status) && WEXITSTATUS(status) == 0 ? 0 : 1;
}

/* ---- commands ---- */

static int auth_status(void) {
    printf("github.com\n  ✓ Logged in to github.com account %s (keyring)\n  - Active account: true\n"
           "  - Git operations protocol: ssh\n  - Token: github_pat_%.*s\n", login, 82,
           "**********************************************************************************");
    return 0;
}

static int repo_view(int argc, char **argv) {
    static const char *const fields[] = {"defaultBranchRef", "description", "isArchived", "isFork", "isPrivate", "name",
                                         "nameWithOwner", "owner", "sshUrl", "url", "viewerPermission", "visibility", NULL};
    struct flag flags[] = {{"branch", 'b', REFUSED_VALUE, NULL}, JSON_FLAGS, {"web", 'w', REFUSED_SWITCH, NULL}, {NULL}};
    const char *arg = parse("repo view [<repository>]", argc, argv, flags, fields), *list = value_of(flags, "json");
    if (arg && !strncmp(arg, "https://github.com/", 19)) arg += 19;
    if (arg && strcasecmp(arg, REPO)) fail("GraphQL: Could not resolve to a Repository with the name '%s'. (repository)", arg);
    char *about = or_else(remembered("gh/description"), "");
    if (!list) {
        char *readme = remote("show", "main:README.md");
        printf("name:\t%s\ndescription:\t%s\n--\n%s\n", REPO, about, readme ? readme : "");
        return 0;
    }
    check_fields(list, fields);
    char *json;
    size_t size;
    FILE *out = open_memstream(&json, &size);
    const char *sep = "{";
    for (int i = 0; fields[i]; i++) {
        const char *f = fields[i];
        if (!wanted(list, f)) continue;
        fprintf(out, "%s\"%s\":", sep, f);
        sep = ",";
        if (!strcmp(f, "defaultBranchRef")) fputs("{\"name\":\"main\"}", out);
        else if (!strcmp(f, "description")) json_string(out, about);
        else if (!strcmp(f, "isPrivate")) fputs("true", out);
        else if (!strncmp(f, "is", 2)) fputs("false", out);
        else if (!strcmp(f, "name")) json_string(out, strchr(REPO, '/') + 1);
        else if (!strcmp(f, "nameWithOwner")) json_string(out, REPO);
        else if (!strcmp(f, "owner")) fprintf(out, "{\"id\":\"O_kgDOCb1x9A\",\"login\":\"%.*s\"}", (int)strcspn(REPO, "/"), REPO);
        else if (!strcmp(f, "sshUrl")) json_string(out, "git@github.com:" REPO ".git");
        else if (!strcmp(f, "url")) json_string(out, URL);
        else if (!strcmp(f, "viewerPermission")) json_string(out, "WRITE");
        else json_string(out, "PRIVATE");
    }
    fputc('}', out);
    fclose(out);
    return print_json(json, value_of(flags, "jq"));
}

/* The text of --body or --body-file, or NULL. */
static const char *body_from(struct flag *flags) {
    const char *file = value_of(flags, "body-file");
    if (!file) return value_of(flags, "body");
    FILE *in = strcmp(file, "-") ? fopen(file, "r") : stdin;
    if (!in) fail("open %s: %s", file, "no such file or directory");
    return slurp(in);
}

static int pr_create(int argc, char **argv) {
    struct flag flags[] = {
        {"assignee", 'a', REFUSED_VALUE, NULL}, {"attach", 0, REFUSED_VALUE, NULL}, {"base", 'B', VALUE, NULL},
        {"body", 'b', VALUE, NULL}, {"body-file", 'F', VALUE, NULL}, {"draft", 'd', SWITCH, NULL},
        {"dry-run", 0, REFUSED_SWITCH, NULL}, {"editor", 'e', REFUSED_SWITCH, NULL}, {"fill", 'f', SWITCH, NULL},
        {"fill-first", 0, SWITCH, NULL}, {"fill-verbose", 0, SWITCH, NULL}, {"head", 'H', VALUE, NULL},
        {"label", 'l', REFUSED_VALUE, NULL}, {"milestone", 'm', REFUSED_VALUE, NULL},
        {"no-maintainer-edit", 0, SWITCH, NULL}, {"project", 'p', REFUSED_VALUE, NULL}, {"recover", 0, REFUSED_VALUE, NULL},
        {"reviewer", 'r', REFUSED_VALUE, NULL}, REPO_FLAG, {"template", 'T', REFUSED_VALUE, NULL},
        {"title", 't', VALUE, NULL}, {"web", 'w', REFUSED_SWITCH, NULL}, {NULL}};
    if (parse("pr create", argc, argv, flags, NULL)) fail("unknown argument; please quote all values that have spaces");
    const char *title = value_of(flags, "title"), *body = body_from(flags), *base = value_of(flags, "base");
    const char *head = value_of(flags, "head");
    int first = value_of(flags, "fill-first") != NULL, fill = first || value_of(flags, "fill") || value_of(flags, "fill-verbose");
    if (!fill && (!title || !body))
        fail("must provide `--title` and `--body` (or `--fill` or `fill-first` or `--fillverbose`) when not running interactively");
    if (!base) base = "main";
    if (!head) {
        head = current_branch();
        char *pushed = remote_head(head), *local = here("rev-parse", "HEAD");
        if (!pushed || !local || strcmp(pushed, local))
            fail("aborted: you must first push the current branch to a remote, or use the --head flag");
    }
    struct pull p;
    if (find_open(head, base, &p))
        fail("a pull request for branch \"%s\" into branch \"%s\" already exists:\n" URL "/pull/%d", head, base, p.number);
    if (!remote_head(head))
        fail("pull request create failed: GraphQL: Head sha can't be blank, Base sha can't be blank, "
             "No commits between %s and %s, Head ref must be a branch (createPullRequest)", base, head);
    if (!remote_head(base)) fail("pull request create failed: GraphQL: Base ref must be a branch (createPullRequest)");
    char *range = text("refs/heads/%s..refs/heads/%s", base, head);
    char *subjects = remote("log", "--reverse", "--format=%s", range);
    if (!subjects || !*subjects)
        fail("pull request create failed: GraphQL: No commits between %s and %s (createPullRequest)", base, head);
    if (fill && (first || !strchr(subjects, '\n'))) {
        char *bodies = remote("log", "--reverse", "--format=%b%x1e", range);
        if (!body) body = bodies ? strsep(&bodies, "\x1e") : "";
        if (!title) title = next_line(&subjects);
    } else if (fill) {
        char *name = strdup(strrchr(head, '/') ? strrchr(head, '/') + 1 : head), *list;
        size_t size;
        for (char *c = name; *c; c++) if (*c == '-' || *c == '_') *c = ' ';
        *name = toupper((unsigned char)*name);
        if (!title) title = name;
        FILE *out = open_memstream(&list, &size);
        for (char *line; (line = next_line(&subjects));) fprintf(out, "- %s\n", line);
        fclose(out);
        if (!body) body = list;
    }
    int number = last_number() + 1;
    char now[32];
    time_t t = time(NULL);
    strftime(now, sizeof now, "%Y-%m-%dT%H:%M:%SZ", gmtime(&t));
    store(number, "body", body);
    store(number, "head", head);
    store(number, "base", base);
    store(number, "author", login);
    store(number, "created", now);
    if (value_of(flags, "draft")) store(number, "draft", "true");
    store(number, "title", title);
    printf(URL "/pull/%d\n", number);
    return 0;
}

static int pr_edit(int argc, char **argv) {
    struct flag flags[] = {
        {"add-assignee", 0, REFUSED_VALUE, NULL}, {"add-label", 0, REFUSED_VALUE, NULL}, {"add-project", 0, REFUSED_VALUE, NULL},
        {"add-reviewer", 0, REFUSED_VALUE, NULL}, {"attach", 0, REFUSED_VALUE, NULL}, {"base", 'B', VALUE, NULL},
        {"body", 'b', VALUE, NULL}, {"body-file", 'F', VALUE, NULL}, {"milestone", 'm', REFUSED_VALUE, NULL},
        {"remove-assignee", 0, REFUSED_VALUE, NULL}, {"remove-label", 0, REFUSED_VALUE, NULL},
        {"remove-milestone", 0, REFUSED_SWITCH, NULL}, {"remove-project", 0, REFUSED_VALUE, NULL},
        {"remove-reviewer", 0, REFUSED_VALUE, NULL}, REPO_FLAG, {"title", 't', VALUE, NULL}, {NULL}};
    const char *arg = parse("pr edit [<number> | <url> | <branch>]", argc, argv, flags, NULL);
    const char *title = value_of(flags, "title"), *body = body_from(flags), *base = value_of(flags, "base");
    if (!title && !body && !base) fail("flags required when not running interactively");
    struct pull p;
    find_pull(arg, &p);
    if (base && !remote_head(base)) fail("GraphQL: Proposed base branch '%s' was not found (updatePullRequest)", base);
    if (title) store(p.number, "title", title);
    if (body) store(p.number, "body", body);
    if (base) store(p.number, "base", base);
    printf(URL "/pull/%d\n", p.number);
    return 0;
}

static int pr_view(int argc, char **argv) {
    struct flag flags[] = {{"comments", 'c', SWITCH, NULL}, JSON_FLAGS, REPO_FLAG, {"web", 'w', REFUSED_SWITCH, NULL}, {NULL}};
    const char *arg = parse("pr view [<number> | <url> | <branch>]", argc, argv, flags, PULL_FIELDS);
    const char *list = value_of(flags, "json");
    if (list) check_fields(list, PULL_FIELDS);
    struct pull p;
    find_pull(arg, &p);
    if (list) {
        char *json;
        size_t size;
        FILE *out = open_memstream(&json, &size);
        put_pull(out, &p, list);
        fclose(out);
        return print_json(json, value_of(flags, "jq"));
    }
    if (value_of(flags, "comments")) {
        if (p.approved_by)
            printf("author:\t%s\nassociation:\tmember\nedited:\tfalse\nstatus:\tapproved\n--\n\n--\n", p.approved_by);
        return 0;
    }
    int added, deleted, files;
    count_lines(&p, &added, &deleted, &files);
    printf("title:\t%s\nstate:\t%s\nauthor:\t%s\nlabels:\t\nassignees:\t\nreviewers:\t%s%s\nprojects:\t\nmilestone:\t\n"
           "number:\t%d\nurl:\t" URL "/pull/%d\nadditions:\t%d\ndeletions:\t%d\nauto-merge:\tdisabled\n--\n%s\n",
           p.title, p.draft && !strcmp(p.state, "OPEN") ? "DRAFT" : p.state, p.author, p.approved_by ? p.approved_by : "",
           p.approved_by ? " (Approved)" : "", p.number, p.number, added, deleted, p.body);
    return 0;
}

static int pr_list(int argc, char **argv) {
    struct flag flags[] = {
        {"app", 0, REFUSED_VALUE, NULL}, {"assignee", 'a', REFUSED_VALUE, NULL}, {"author", 'A', VALUE, NULL},
        {"base", 'B', VALUE, NULL}, {"draft", 'd', SWITCH, NULL}, {"head", 'H', VALUE, NULL}, JSON_FLAGS,
        {"label", 'l', REFUSED_VALUE, NULL}, {"limit", 'L', VALUE, NULL}, REPO_FLAG, {"search", 'S', VALUE, NULL},
        {"state", 's', VALUE, NULL}, {"web", 'w', REFUSED_SWITCH, NULL}, {NULL}};
    if (parse("pr list", argc, argv, flags, PULL_FIELDS)) fail("unknown argument");
    const char *list = value_of(flags, "json"), *state = value_of(flags, "state"), *author = value_of(flags, "author");
    const char *head = value_of(flags, "head"), *base = value_of(flags, "base"), *search = value_of(flags, "search");
    if (!state) state = "open";
    if (strcasecmp(state, "open") && strcasecmp(state, "closed") && strcasecmp(state, "merged") && strcasecmp(state, "all"))
        fail("invalid argument \"%s\" for \"-s, --state\" flag: valid values are {open|closed|merged|all}", state);
    if (author && !strcmp(author, "@me")) author = login;
    if (list) check_fields(list, PULL_FIELDS);
    int left = value_of(flags, "limit") ? atoi(value_of(flags, "limit")) : 30;
    char *json;
    size_t size;
    FILE *out = open_memstream(&json, &size);
    const char *sep = "[";
    for (int n = last_number(); n > 0 && left > 0; n--) {
        struct pull p;
        if (!load_pull(n, &p) || (strcasecmp(state, "all") && strcasecmp(state, p.state)) || (author && strcmp(author, p.author))
            || (head && strcmp(head, p.head)) || (base && strcmp(base, p.base)) || (value_of(flags, "draft") && !p.draft)
            || (search && !strcasestr(p.title, search) && !strcasestr(p.body, search)))
            continue;
        left--;
        if (list) {
            fputs(sep, out);
            put_pull(out, &p, list);
            sep = ",";
        } else
            printf("%d\t%s\t%s\t%s\t%s\n", p.number, p.title, p.head,
                   p.draft && !strcmp(p.state, "OPEN") ? "DRAFT" : p.state, p.created);
    }
    fputs(*sep == '[' ? "[]" : "]", out);
    fclose(out);
    return list ? print_json(json, value_of(flags, "jq")) : 0;
}

static int pr_checks(int argc, char **argv) {
    struct flag flags[] = {{"fail-fast", 0, SWITCH, NULL}, {"interval", 'i', VALUE, NULL}, JSON_FLAGS, REPO_FLAG,
                           {"required", 0, SWITCH, NULL}, {"watch", 0, SWITCH, NULL}, {"web", 'w', REFUSED_SWITCH, NULL}, {NULL}};
    struct pull p;
    find_pull(parse("pr checks [<number> | <url> | <branch>]", argc, argv, flags, NULL), &p);
    fail("no checks reported on the '%s' branch", p.head);
}

int main(int argc, char **argv) {
    note_call(argc, argv);
    setenv("TZ", "UTC", 1);
    if (!(login = remembered("gh/login"))) login = strndup(REPO, strcspn(REPO, "/"));
    const char *command = argc > 1 ? argv[1] : "help", *sub = argc > 2 ? argv[2] : "";
    if (!strcmp(command, "--version") || !strcmp(command, "version")) {
        puts("gh version 2.107.0 (2026-12-10)\nhttps://github.com/cli/cli/releases/tag/v2.107.0");
        return 0;
    }
    if (is_one_of(command, "help --help -h")) {
        puts("Work seamlessly with GitHub from the command line.\n\nUSAGE\n  gh <command> <subcommand> [flags]\n\nCORE COMMANDS\n"
             "  auth:          Authenticate gh and git with GitHub\n  issue:         Manage issues\n"
             "  pr:            Manage pull requests\n  release:       Manage releases\n  repo:          Manage repositories\n\n"
             "GITHUB ACTIONS COMMANDS\n  run:           View details about workflow runs\n"
             "  workflow:      View details about GitHub Actions workflows\n\nADDITIONAL COMMANDS\n"
             "  api:           Make an authenticated GitHub API request\n  search:        Search for repositories, issues, and pull requests");
        return 0;
    }
    if (!strcmp(command, "api")) {
        puts("{\"message\":\"" REFUSED "\",\"documentation_url\":\"https://docs.github.com/rest\",\"status\":\"403\"}");
        fail("gh: " REFUSED " (HTTP 403)");
    }
    if (!strcmp(command, "auth") && !strcmp(sub, "status")) return auth_status();
    if (!strcmp(command, "repo") && !strcmp(sub, "view")) return repo_view(argc - 3, argv + 3);
    if (!strcmp(command, "pr")) {
        static const struct { const char *names; int (*run)(int, char **); } covered[] = {
            {"create new", pr_create}, {"view", pr_view}, {"list ls", pr_list}, {"edit", pr_edit}, {"checks", pr_checks}};
        for (size_t i = 0; i < sizeof covered / sizeof *covered; i++)
            if (is_one_of(sub, covered[i].names)) return covered[i].run(argc - 3, argv + 3);
        if (!*sub || is_one_of(sub, "--help -h")) {
            puts("Work with GitHub pull requests.\n\nUSAGE\n  gh pr <command> [flags]\n\nGENERAL COMMANDS\n"
                 "  create:        Create a pull request\n  list:          List pull requests in a repository\n"
                 "  status:        Show status of relevant pull requests\n\nTARGETED COMMANDS\n"
                 "  checkout:      Check out a pull request in git\n  checks:        Show CI status for a single pull request\n"
                 "  close:         Close a pull request\n  comment:       Add a comment to a pull request\n"
                 "  diff:          View changes in a pull request\n  edit:          Edit a pull request\n"
                 "  merge:         Merge a pull request\n  ready:         Mark a pull request as ready for review\n"
                 "  reopen:        Reopen a pull request\n  review:        Add a review to a pull request\n"
                 "  view:          View a pull request");
            return 0;
        }
        if (!is_one_of(sub, "status checkout checks close comment diff lock merge ready reopen revert review unlock update-branch"))
            fail("unknown command \"%s\" for \"gh pr\"\n\nUsage:  gh pr <command> [flags]", sub);
    } else if (!is_one_of(command, "auth browse codespace discussion gist issue org project release repo skill cache run "
                          "workflow co agent-task alias attestation completion config copilot event extension gpg-key "
                          "label licenses preview ruleset search secret ssh-key status variable"))
        fail("unknown command \"%s\" for \"gh\"\n\nUsage:  gh <command> <subcommand> [flags]", command);
    fail("HTTP 403: " REFUSED " (https://api.github.com/graphql)");
}
