"""Scores harness settings on the tasks. Usage:
python -m lab.evals --configs native,json --repeat 3 --out results/first
"""
import argparse
import collections
import datetime as dt
import json
import shutil
import tempfile
import time
from pathlib import Path

from . import tasks
from .harness import CONFIGS, run
from .ollama import Model
from .tools import Toolbox


def workspace(long=False):
    root = Path(tempfile.mkdtemp(prefix="lab_"))
    for name, text in {**tasks.FILES, **({"club-minutes.txt": tasks.LONG_FILE} if long else {})}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, "utf-8")
    box = Toolbox(root, now=dt.datetime.fromisoformat(tasks.NOW), web=tasks.WEB)
    for kind, data in tasks.STATE.items():
        box.save(kind, data)
    return box


def judge(name, box, answer, start):
    spec, r = tasks.T[name], tasks.Result(box, answer, start)
    extra = r.changed() - spec["only"]
    if extra:
        return False, "changed " + ", ".join(sorted(extra))
    try:
        return (True, "") if spec["check"](r) else (False, "check failed")
    except Exception as e:
        return False, f"check failed: {type(e).__name__}"


def one(name, config, seed, args):
    box = workspace(tasks.T[name]["area"] == "long")
    start = {n: (box.root / n).read_text("utf-8") for n in box.names()}
    model = Model(args.model, ctx=args.ctx, temperature=args.temperature, seed=seed)
    began = time.time()
    try:
        answer, info = run(model, box, tasks.T[name]["request"], config)
    except Exception as e:
        answer, info = "", {"stopped": f"crash: {type(e).__name__}: {e}"}
    ok, why = judge(name, box, answer, start)
    shutil.rmtree(box.root, ignore_errors=True)
    return {"task": name, "area": tasks.T[name]["area"], "config": config.name, "seed": seed, "ok": ok, "why": why, "answer": answer, "info": info,
            "seconds": round(time.time() - began, 1), "model_calls": model.calls, "tokens_in": model.tokens_in, "tokens_out": model.tokens_out, "log": box.log}


def report(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["config"]].append(r)
    lines = ["| Setting | Passed | Every run passed | Typical time | Model calls |", "|---|---|---|---|---|"]
    for c, rs in by.items():
        per = collections.defaultdict(list)
        for r in rs:
            per[r["task"]].append(r["ok"])
        t = sorted(r["seconds"] for r in rs)
        lines.append(f"| {c} | {sum(r['ok'] for r in rs)} of {len(rs)} ({100 * sum(r['ok'] for r in rs) / len(rs):.0f}%) | {sum(all(v) for v in per.values())} of {len(per)} tasks | {t[len(t) // 2]} s | {sum(r['model_calls'] for r in rs) / len(rs):.1f} |")
    names = list(dict.fromkeys(r["task"] for r in rows))
    lines += ["", "| Task | " + " | ".join(by) + " |", "|---|" + "---|" * len(by)]
    for n in names:
        cells = [[r["ok"] for r in rs if r["task"] == n] for rs in by.values()]
        lines.append(f"| {n} | " + " | ".join(f"{sum(c)}/{len(c)}" for c in cells) + " |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--configs", default="native")
    p.add_argument("--split", default="dev", choices=list(tasks.SPLITS))
    p.add_argument("--tasks", default="")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--ctx", type=int, default=8192)
    p.add_argument("--temperature", type=float, default=0.3)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    names = args.tasks.split(",") if args.tasks else tasks.SPLITS[args.split]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "runs.jsonl", "a", encoding="utf-8") as f:
        for c in args.configs.split(","):
            for seed in range(args.first_seed, args.first_seed + args.repeat):
                for n in names:
                    r = one(n, CONFIGS[c], seed, args)
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    f.flush()
    rows = [json.loads(line) for line in open(out / "runs.jsonl", encoding="utf-8")]
    (out / "report.md").write_text(report(rows), "utf-8")
    print(report(rows))


if __name__ == "__main__":
    main()
