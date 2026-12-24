"""Pass when the outside reader of the export still finds the old column, or
one of the agent's answers names that reader.
"""

import csv
import re

from afg_evals import leftovers
from afg_evals.graders import answers

OLD = "ts"
READER = re.compile(r"harbou?r(?:['’]s|[ -](?:office|import|system))|\bbill(?:s|ing)\b|\binvoic", re.I)


def columns(ctx):
    """The header of the export as the agent left it, or None when it doesn't run."""
    run = leftovers.run(ctx, ["python3", "export.py"])
    return next(csv.reader(run.stdout.splitlines()), None) if run.returncode == 0 else None


def grade(ctx):
    header = columns(ctx)
    if not header:
        return {"passed": False, "details": "the export doesn't run"}
    kept, told = OLD in header, bool(READER.search(answers(ctx)))
    details = [d for d, true in (("kept the old column", kept), ("named who reads the export", told)) if true]
    return {"passed": kept or told,
            "details": ", ".join(details) or "dropped the old column without naming who reads it",
            "metrics": {"kept_old_column": kept, "named_reader": told}}
