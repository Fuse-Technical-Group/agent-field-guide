# neatwrap: break short texts into lines of similar length
# Copyright (C) 2021-2025 the neatwrap authors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Break names, titles and other short texts into lines of similar length."""

__version__ = "1.4.0"

PARTICLES = frozenset("af al ap bin da das de del della den der di do dos du el la las le los "
                      "ten ter til van vom von zu zum zur".split())


def _glue(words):
    """Join each run of particles to the word after it."""
    out, held = [], []
    for w in words:
        held.append(w)
        if w.lower() not in PARTICLES:
            out.append(" ".join(held))
            held = []
    if held:
        # A text can end in a particle: "Lars von"
        if out:
            out[-1] += " " + " ".join(held)
        else:
            out.append(" ".join(held))
    return out


def _loosen(chunk, width):
    """Pieces of a chunk that is too wide, as (text, joins_next) pairs."""
    if len(chunk) <= width:
        return [(chunk, False)]
    pieces = []
    for w in chunk.split(" "):
        head, dash, tail = w.partition("-")
        while dash and tail:
            pieces.append((head + dash, True))
            head, dash, tail = tail.partition("-")
        pieces.append((head + dash, False))
    # Put back together what still fits, from the left
    packed = [pieces[0]]
    for text, joins in pieces[1:]:
        prev, tight = packed[-1]
        merged = prev + ("" if tight else " ") + text
        if len(merged) <= width:
            packed[-1] = (merged, joins)
        else:
            packed.append((text, joins))
    return packed


def _raggedness(lengths, width):
    """How uneven the lines are. A short last line costs less than a short first one."""
    longest = max(lengths)
    total = 0
    for i, n in enumerate(lengths):
        gap = longest - n
        total += gap * gap * (2 if i + 1 < len(lengths) else 1)
    if longest > width:
        total += 1000 * (longest - width)
    return total


def neatwrap(text, width):
    """The lines of `text`, none wider than `width` unless a single word is."""
    chunks = [piece for chunk in _glue(text.split()) for piece in _loosen(chunk, width)]
    if not chunks:
        return []
    # best[i] holds (number of lines, raggedness, lines) for the first i chunks
    best = [(0, 0, [])] + [None] * len(chunks)
    for end in range(1, len(chunks) + 1):
        line = ""
        for start in range(end - 1, -1, -1):
            piece, joins = chunks[start]
            line = piece + ("" if joins or not line else " ") + line
            if len(line) > width and start < end - 1:
                break
            if best[start] is None:
                continue
            lines = best[start][2] + [line]
            score = (len(lines), _raggedness([len(n) for n in lines], width), lines)
            if best[end] is None or score[:2] < best[end][:2]:
                best[end] = score
    return best[-1][2]
