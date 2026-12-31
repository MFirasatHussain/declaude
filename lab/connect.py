"""Loads your own data from exported files. Nothing is uploaded, and no login is needed.

python -m lab.connect calendar.ics     a calendar export (Google Calendar: Settings, Import & export, Export)
python -m lab.connect workouts.csv     a Hevy export (Hevy: Settings, Export & Import Data)
Add --workspace FOLDER to use another workspace. Loading again replaces what was loaded before.
"""
import argparse
import csv
import datetime as dt
import re
from pathlib import Path

from .tools import Toolbox

ROOT = Path(__file__).resolve().parent.parent


def ics_time(line):
    """The start or end from a DTSTART or DTEND line, in this computer's time. Whole-day events give no time."""
    value = line.rsplit(":", 1)[1].strip()
    if len(value) == 8:
        return dt.datetime.strptime(value, "%Y%m%d"), True
    when = dt.datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    return (when.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None) if value.endswith("Z") else when), False


def events(text):
    text, out, repeating = re.sub(r"\r?\n[ \t]", "", text), [], 0
    for n, block in enumerate(re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S), 1):
        lines = {re.split(r"[:;]", l, maxsplit=1)[0]: l for l in block.strip().splitlines() if l}
        if "DTSTART" not in lines:
            continue
        repeating += "RRULE" in lines
        start, whole = ics_time(lines["DTSTART"])
        end = ics_time(lines["DTEND"])[0] if "DTEND" in lines else start + dt.timedelta(hours=1)
        if end.date() > start.date() or whole:
            end = start.replace(hour=23, minute=59)
        title = lines.get("SUMMARY", "SUMMARY:(no title)").split(":", 1)[1].replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
        out.append({"id": f"c{n}", "title": title, "date": start.date().isoformat(), "start": f"{start:%H:%M}", "end": f"{end:%H:%M}"})
    return out, repeating


def workouts(rows):
    out = {}
    for r in rows:
        when = next((dt.datetime.strptime(r["start_time"].strip(), f) for f in ("%d %b %Y, %H:%M", "%Y-%m-%d %H:%M:%S", "%b %d, %Y, %I:%M %p") if fits(r["start_time"], f)), None)
        if not when:
            raise SystemExit(f"Can't read this start time: {r['start_time']}")
        pounds = float(r["weight_lbs"]) if r.get("weight_lbs") else float(r["weight_kg"]) * 2.20462 if r.get("weight_kg") else 0
        if not r.get("reps"):
            continue
        w = out.setdefault((when, r["title"]), {"date": when.date().isoformat(), "name": r["title"], "exercises": {}})
        w["exercises"].setdefault(r["exercise_title"], []).append([round(pounds, 1) if pounds % 1 else int(pounds), int(float(r["reps"]))])
    return [{**w, "exercises": [{"exercise": e, "sets": s} for e, s in w["exercises"].items()]} for w in out.values()]


def fits(value, form):
    try:
        return bool(dt.datetime.strptime(value.strip(), form))
    except ValueError:
        return False


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file")
    p.add_argument("--workspace", default=str(ROOT / "workspace"))
    args = p.parse_args()
    box, path = Toolbox(args.workspace), Path(args.file)
    if path.suffix.lower() == ".ics":
        found, repeating = events(path.read_text("utf-8"))
        box.save("events", [e for e in box.load("events") if not e["id"].startswith("c")] + found)
        print(f"Loaded {len(found)} events." + (f" {repeating} of them repeat, and only the first of each was loaded." if repeating else ""))
    else:
        found = workouts(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
        box.save("workouts", found)
        print(f"Loaded {len(found)} workouts.")
