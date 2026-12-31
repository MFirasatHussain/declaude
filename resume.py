"""Finishes the final run on the frozen code: only missing tasks, and only while the PC has memory to spare.
Runs that died because Ollama ran out of memory are done again; real failures are kept."""
import argparse
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runs/snap-07-final-hold-hold"))
from lab import evals, tasks  # noqa: E402
from lab.harness import CONFIGS  # noqa: E402


class Status(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("phys", "phys_free", "commit", "commit_free", "virt", "virt_free", "ext")]


def free_gb():
    s = Status(size=ctypes.sizeof(Status))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.commit_free / 2**30


def wait_for_memory(start=9.0):
    """The model takes about 6 GB, so start with at least 9 free."""
    while free_gb() < start:
        time.sleep(20)


args = argparse.Namespace(model="qwen3.5:4b", ctx=8192, temperature=0.3)
configs = ["native", "v4", "v4+think"]
wait_for_memory()
print("started", time.strftime("%H:%M"), flush=True)
for split in ("hold", "hard-hold"):
    parts = ROOT / f"runs/parts/07-final-{split}-{split}"
    kept = []
    for seed in range(3):
        for c in configs:
            f = parts / f"{c}-{seed}/runs.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            rows = [json.loads(l) for l in open(f, encoding="utf-8")] if f.exists() else []
            rows = [r for r in rows if "crash" not in r["info"]["stopped"]]
            for n in tasks.SPLITS[split]:
                while n not in [r["task"] for r in rows]:
                    if free_gb() < 2.0:
                        print("low memory, pausing", time.strftime("%H:%M"), flush=True)
                        subprocess.run(["ollama", "stop", args.model], capture_output=True)
                        time.sleep(5)
                        wait_for_memory()
                    r = evals.one(n, CONFIGS[c], seed, args)
                    if "HTTPError" in r["info"]["stopped"] or "URLError" in r["info"]["stopped"]:
                        print("Ollama error, trying again:", n, flush=True)
                        time.sleep(15)
                        continue
                    rows.append(r)
                    f.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), "utf-8")
            kept += rows
    out = ROOT / f"results/07-final-{split}"
    out.mkdir(parents=True, exist_ok=True)
    kept.sort(key=lambda r: (configs.index(r["config"]), r["seed"]))
    (out / "runs.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in kept), "utf-8")
    (out / "report.md").write_text(evals.report(kept), "utf-8")
    print(split + "\n" + evals.report(kept), flush=True)
print("finished", time.strftime("%H:%M"), flush=True)
