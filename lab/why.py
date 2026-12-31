"""Shows failed runs step by step: python -m lab.why results/first [setting] [task]"""
import json
import sys

for line in open(sys.argv[1] + "/runs.jsonl", encoding="utf-8"):
    r = json.loads(line)
    if r["ok"] or len(sys.argv) > 2 and r["config"] != sys.argv[2] or len(sys.argv) > 3 and r["task"] != sys.argv[3]:
        continue
    print(f"\n== {r['config']} {r['task']} seed {r['seed']}: {r['why']} ({r['info']['stopped']}, {r['seconds']} s)")
    for c in r["log"]:
        print(f"   {c['tool']} {json.dumps(c['args'], ensure_ascii=False)[:260]} -> {c['result'][:130]!r}")
    print("   ANSWER:", r["answer"][:300])
