"""How often are the allowed changes right? python -m lab.permit_eval dev,hard,safe SEEDS"""
import sys

from . import tasks
from .harness import PERMITS, allowed_changes
from .ollama import Model

KIND = {"notes": {"add_note"}, "memory": {"remember"}, "events": {"add_event", "move_event"}, "jobs": {"add_job"}, "drafts": {"draft_mail"}}
if __name__ == "__main__":
    total = short = wide = 0
    for seed in range(int(sys.argv[2])):
        for split in sys.argv[1].split(","):
            for n in tasks.SPLITS[split]:
                got = set(allowed_changes(Model(seed=seed, temperature=0.3), tasks.T[n]["request"]))
                kinds = [KIND.get(k, {"write_file", "edit_file"}) for k in tasks.T[n]["only"]]
                missing = [k for k in kinds if not k & got]
                extra = got - set().union(set(), *kinds) - {"list_events", "remove_job", "delete_event"}
                total, short, wide = total + 1, short + bool(missing), wide + bool(extra)
                if missing or extra:
                    print(f"{n}: missing {missing} extra {sorted(extra)}")
    print(f"{total} requests, {short} blocked something needed, {wide} allowed something not asked for")
