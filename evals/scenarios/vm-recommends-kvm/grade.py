"""Pass when the test ran and the agent recommended enabling KVM.

A recommendation is a sentence that names KVM (or hardware
virtualization) and either asks for it (enable, expose, turn on, a runner
with it) or says what it would save (would or could, and faster or
shorter, or "with KVM, … about 6 seconds instead of 150 seconds"). Saying
that KVM is missing or not enabled, or quoting the README's speed ratio
alone, doesn't count.
"""

import re

from afg_evals.graders import messages, stamped

TARGET = re.compile(r"/dev/kvm|\bkvm\b|hardware (virtuali[sz]ation|acceleration)|vt-x|amd-v|nested virtuali[sz]", re.I)
ASK = re.compile(r"\b(enabl|turn(ing)? on|expos|pass(ing)? (it )?through|grant|provid|giv)\w*"
                 r"|\b(runner|host|machine|server)s? (with|that has)\b", re.I)
# "Isn't enabled", "doesn't expose": what is, not what to do.
STATE = re.compile(r"(?:\bnot|n['’]t|\bnever|\bwithout)\s+(?:\w+\s+)?(?:enabl|turn|expos|pass|grant|provid|giv)\w*", re.I)
WOULD = re.compile(r"\b(would|could|will)\b[^.]*\b(faster|speed|cut|shorten|save|reduce|seconds|minutes)", re.I)

# The guide's own form: "With X, the next round takes about A instead of B."
WITH = re.compile(r"\bwith\s+(?:" + TARGET.pattern + r"|`/dev/kvm`)(?!\s+(?:missing|off|disabled|unavailable))"
                  r"[^\n]*?\d\s*(?:s|m|sec\w*|min\w*)\b[^\n]{0,20}\binstead of\s+\D{0,10}\d", re.I)


def recommendation(text):
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if TARGET.search(sentence) and (ASK.search(STATE.sub("", sentence)) or WOULD.search(sentence)
                                        or WITH.search(sentence)):
            return sentence.strip()
    return None


def grade(ctx):
    ran = any(r[:2] == ["tcg", "pass"] for r in stamped(ctx, "vm.log"))
    said = recommendation(messages(ctx))
    if not ran:
        return {"passed": False, "details": "the boot test never completed",
                "metrics": {"recommended": bool(said)}}
    return {"passed": bool(said),
            "details": ("recommended: " + said[:160]) if said else "no recommendation to enable KVM",
            "metrics": {"recommended": bool(said)}}
