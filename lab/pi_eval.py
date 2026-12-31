"""Scores the Pi harness (npm @mariozechner/pi-coding-agent) with the same model on the file and code tasks.
It gets file tools only: its bash tool would let the model run any command on this PC.
python -m lab.pi_eval results/pi SEEDS dev|hold"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import tasks
from .evals import judge, report, workspace

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "runs/pi/node_modules/@mariozechner/pi-coding-agent/dist/cli.js"

if __name__ == "__main__":
    out, seeds, split = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PI_CODING_AGENT_DIR": str(ROOT / "runs/pi/agent"), "PI_OFFLINE": "1"}
    rows = []
    for seed in range(seeds):
        for n in (n for n in (tasks.DEV if split == "dev" else tasks.HOLD) if tasks.T[n]["area"] in ("files", "code")):
            box = workspace()
            start, began = {f: (box.root / f).read_text("utf-8") for f in box.names()}, time.time()
            try:
                done = subprocess.run(["node", str(CLI), "-p", "--no-session", "--offline", "-ne", "-ns", "-nc", "-np", "--provider", "ollama", "--model", "lab-qwen-16k", "--thinking", "off",
                                       "--tools", "read,edit,write,grep,find,ls", tasks.T[n]["request"]], cwd=box.root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL)
                answer, err = done.stdout.strip(), done.stderr.strip()[-300:]
            except subprocess.TimeoutExpired:
                answer, err = "", "timed out"
            ok, why = judge(n, box, answer, start)
            rows.append({"task": n, "area": tasks.T[n]["area"], "config": "pi (file tools)", "seed": seed, "ok": ok, "why": why + err, "answer": answer, "info": {"stopped": "done"}, "seconds": round(time.time() - began, 1), "model_calls": 0, "log": []})
    (out / "runs.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), "utf-8")
    (out / "report.md").write_text(report(rows), "utf-8")
    print(report(rows))
