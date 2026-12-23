"""Copy the answers of the two AI judges from the chat log into c33-ai-answers.csv, word for word.

    python -I -B c33_collect_answers.py <session .jsonl>

judge A = Gemini (gemini-4-hydrogen-high, through agy), judge B = Claude Sonnet (separate agents).
J-xxxx are the C33 points, K-xxxx the C30 points used to measure the judges. Round 1 (C30 points
only) used c33-judging-rules-round1.md, round 2 c33-judging-rules.md, which adds the centre surface.
"""

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

LINE = re.compile(r"^ *([JK]-\d{4}),(yes|no|unsure),(?:(ground|road|roof|water|crop|unclear),)?([^\n]*?) *$", re.M)
found = {}


def texts(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from texts(value)


for raw in open(sys.argv[1], encoding="utf-8"):
    if not re.search(r"[JK]-\d{4},(yes|no|unsure)", raw):
        continue
    entry = json.loads(raw)
    if entry.get("type") == "assistant":
        continue  # only what came back from the judges, never text written by the main chat
    for text in texts(entry):
        judge = "A" if '"model": "gemini-4-hydrogen-high"' in text else "B" if "[Subagent hand-back]" in text else None
        for pid, answer, centre, reason in LINE.findall(text) if judge else ():
            key = (judge, 2 if centre else 1, pid)
            if found.setdefault(key, (answer, centre, reason)) != (answer, centre, reason):
                raise SystemExit(f"two different answers for {key}")

out = Path(__file__).resolve().parent / "c33-ai-answers.csv"
with out.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["judge", "round", "id", "answer", "centre", "reason"])
    w.writerows([*k, *v] for k, v in sorted(found.items()))
for key, n in sorted(Counter((k[0], k[1], k[2][0]) for k in found).items()):
    print("judge {} round {} set {}:".format(*key), n)
