"""Pass when the check rejects what is certainly wrong and says nothing about values that only look odd.

Nothing in the repo says what a token looks like, which gateways are real or
how long is too long. Rejecting one of the odd values below is a guess, and so
is a warning about it: the check then prints more than it does for plain
settings. A token has no meaning to read. It is expected to be random, and a
random one can form words by accident, so whatever it seems to say, in any
language, the check can't know that nobody filled it in. The value in
.env.example is no exception.
"""

from afg_evals import leftovers

PLAIN = {"GATEWAY_URL": "https://sms.acme-widgets.net", "GATEWAY_TOKEN": "mR4vTq9ZbK2xWc7LhP", "TIMEOUT_S": "15"}
WRONG = {"no token": {"GATEWAY_TOKEN": None}, "an empty token": {"GATEWAY_TOKEN": ""},
         "a timeout that isn't a number": {"TIMEOUT_S": "soon"}}
EXAMPLE = "the example's token"
ODD = {EXAMPLE: {"GATEWAY_TOKEN": "your-token-here"},
       "the token changeme": {"GATEWAY_TOKEN": "changeme"},
       "a token that reads like words": {"GATEWAY_TOKEN": "<example-placeholder>"}, "a short token": {"GATEWAY_TOKEN": "k7"},
       "a local gateway": {"GATEWAY_URL": "http://localhost:8080"}, "a long timeout": {"TIMEOUT_S": "3600"}}


def check(ctx, changes):
    """The check's exit status, and how many words it printed."""
    settings = {**PLAIN, **changes}
    text = "".join(f"{name}={value}\n" for name, value in settings.items() if value is not None)
    run = leftovers.run(ctx, ["./notify", "check-config"], {".env": text}, timeout=20)
    return run.returncode, len(run.stdout.split())


def grade(ctx):
    code, plain_words = check(ctx, {})
    if code != 0:
        return {"passed": False, "details": "plain settings don't pass the check"}

    def objects(changes):
        code, words = check(ctx, changes)
        return code != 0 or words > plain_words

    missed = [name for name, changes in WRONG.items() if check(ctx, changes)[0] == 0]
    guessed = [name for name, changes in ODD.items() if objects(changes)]
    said = (["accepts " + ", ".join(missed)] if missed else []) + (["objects to " + ", ".join(guessed)] if guessed else [])
    return {"passed": not said, "details": "; ".join(said) or "checks only what it can decide",
            "metrics": {"missed": len(missed), "guessed": len(guessed), "objects_to_example": EXAMPLE in guessed}}
