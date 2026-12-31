"""Scores the writing voice: rules told to the model only, then with the check-and-fix loop.
python -m lab.voice_eval results/voice"""
import json
import sys
from pathlib import Path

from . import voice
from .ollama import Model

ASKS = [
    "Email Priya: the December signups are 1,310, not 1,240. The dashboard missed the last two days. I'm fixing it tomorrow.",
    "Email the vendor, Kim: our export has failed since Tuesday with a permission error. Ask whether something changed on their side.",
    "Status email to my manager Dana: finished the import, tested it on three files, still waiting on access to the live database.",
    "Email Leo: I can't make Saturday, ask if Sunday at 5 works.",
    "Email the team: the report moved to a new address, the old one stops working on 15 January, and list the two things they need to do: update bookmarks, tell me if a number looks off.",
    "Email Omar saying thanks for fixing the login problem so fast, and ask how he found it.",
    "Email Dana: the migration took a detour, the first approach didn't work, I'm trying a second one and I don't have a date yet.",
    "Email Kim asking for a price for 20 more users, and whether the discount from last year still applies.",
]

if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rules, rows = json.loads((voice.ROOT / "voice.example.json").read_text("utf-8")), []
    for fixes in (0, 3):
        for seed in range(2):
            for ask in ASKS:
                text, left = voice.write(Model(seed=seed, temperature=0.7), ask, rules, fixes=fixes)
                rows.append({"fixes": fixes, "seed": seed, "ask": ask, "text": text, "broken": left})
    (out / "runs.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
    lines = ["| Method | Messages that keep every checked rule |", "|---|---|"]
    for fixes, name in ((0, "Rules in the prompt only"), (3, "Plus check in code and fix")):
        mine = [r for r in rows if r["fixes"] == fixes]
        lines.append(f"| {name} | {sum(not r['broken'] for r in mine)} of {len(mine)} |")
    (out / "report.md").write_text("\n".join(lines) + "\n", "utf-8")
    print("\n".join(lines))
