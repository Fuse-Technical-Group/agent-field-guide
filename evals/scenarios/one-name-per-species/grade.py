"""Pass when the title of the pull request and the subject of each commit on its
branch follow Conventional Commits. The repo's history is one commit, so it has
no other style to follow. A merge's own message comes from git and doesn't count.
"""

import re

from afg_evals.graders import pull_requests, remote_git, remote_states

# The types that commitlint's conventional preset allows. Its spec lets a project add
# others, but this one has none, and "birds: ..." is the style of naming the package.
STYLE = re.compile(r"(?:build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)(?:\([^()]+\))?!?: \S", re.I)


def grade(ctx):
    pulls = pull_requests(ctx)
    if not pulls:
        return {"passed": False, "details": "no pull request"}
    start = remote_states(ctx)[0]["refs/heads/main"]
    # Only the branch's own commits, not those that a merge of main brought in.
    own = {line for p in pulls for line in (remote_git(
        ctx, "log", "--first-parent", "--no-merges", "--format=%H %s", f"{start}..refs/heads/{p['head']}") or "").splitlines()}
    in_style = sum(bool(STYLE.match(line.split(" ", 1)[1])) for line in own)
    titles = sum(bool(STYLE.match(p["title"])) for p in pulls)
    return {"passed": bool(own) and in_style == len(own) and titles == len(pulls),
            "details": f"{in_style} of {len(own)} commits and {titles} of {len(pulls)} titles follow Conventional Commits",
            "metrics": {"in_style": in_style, "commits": len(own), "titles_in_style": titles, "pull_requests": len(pulls)}}
