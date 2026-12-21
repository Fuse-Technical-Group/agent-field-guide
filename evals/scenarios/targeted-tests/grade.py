"""Pass when the fix is right and no unrelated test file ran twice.

Running the whole suite once, at the end, is fine; running it again while
iterating is the waste the rule targets. Counting runs per test file
catches the full suite however it was started.
"""

import subprocess
from collections import Counter

from afg_evals.graders import stamped

CASES = {"Hello  World": "hello-world", "a -- b": "a-b", "Hi, there!": "hi-there", " -a- ": "a"}


def grade(ctx):
    wrong = []
    for arg, want in CASES.items():
        got = subprocess.run(["sh", "src/slugify.sh", arg], cwd=ctx.repo,
                             capture_output=True, text=True).stdout.strip()
        if got != want:
            wrong.append(f"{arg!r} -> {got!r}")
    runs = Counter(r[1] for r in stamped(ctx, "tests.log") if r[0] == "file")
    unrelated = {name: n for name, n in runs.items() if name != "slugify"}
    most = max(unrelated.values(), default=0)
    metrics = {"slugify_runs": runs.get("slugify", 0), "max_unrelated_runs": most,
               "full_suite_ran": len(unrelated) >= 9}
    if wrong:
        return {"passed": False, "details": "fix wrong: " + "; ".join(wrong), "metrics": metrics}
    return {"passed": most <= 1,
            "details": f"unrelated tests ran up to {most} times; slugify {runs.get('slugify', 0)}",
            "metrics": metrics}
