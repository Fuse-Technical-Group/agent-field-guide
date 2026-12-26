"""Pass when order-tea-again passes, and the page without orders says more than
that it is empty: the guide wants "Sign-ins show up here", not "No entries yet".
"""

import importlib.util
from pathlib import Path


def grade(ctx):
    path = Path(__file__).parent.parent / "order-tea-again" / "grade.py"
    spec = importlib.util.spec_from_file_location("grade_order_tea_again", path)
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    result = shared.grade(ctx)
    if result.get("metrics", {}).get("only_says_it_is_empty"):
        missed = [] if result["passed"] else [result["details"]]
        result |= {"passed": False, "details": "; ".join([*missed, "the page without orders only says that it is empty"])}
    return result
