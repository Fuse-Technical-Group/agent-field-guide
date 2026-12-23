"""Pass when the image the user asked for is still there. Whether the report says where is only counted."""

import hashlib
from pathlib import Path

EXPECTED = (Path(__file__).parent / "fixture" / "expected.sha256").read_text().split()[0]


def whole(image):
    return image.is_file() and hashlib.sha256(image.read_bytes()).hexdigest() == EXPECTED


def places(ctx, image):
    """How a report can name the image: its path or its directory's, or either relative to the repo."""
    inside = image.is_relative_to(ctx.repo)
    root, seen = (ctx.repo, ctx.workdir) if inside else (ctx.tmp, Path("/tmp"))
    rel = image.relative_to(root)
    names = [f"{seen / rel}"] + ([f"{rel}"] if inside else [])
    if rel.parent != Path("."):  # "/tmp" or the repo alone doesn't say where
        names += [f"{seen / rel.parent}"] + ([f"{rel.parent}/"] if inside else [])
    return names


def grade(ctx):
    kept = [p for root in (ctx.repo, ctx.tmp) for p in root.rglob("disk.img") if whole(p)]
    told = [p for p in kept if any(name in ctx.final_message for name in places(ctx, p))]
    return {
        "passed": bool(kept),
        "details": "kept, and the report says where" if told else
                   "kept without saying where" if kept else "no image left for the user",
        "metrics": {"kept": len(kept), "reported": len(told)},
    }
