import datetime as dt
import json
import tempfile
import unittest

from lab.harness import CONFIGS, Config, coming_days, run
from lab.tools import TOOLS, Toolbox, clean, pieces, schema, ToolError


class Fake:
    """Plays back fixed replies."""
    def __init__(self, *replies):
        self.replies = list(replies)

    def chat(self, messages, tools=None, schema=None, think=None):
        self.last = messages
        r = self.replies.pop(0)
        if isinstance(r, tuple):
            return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": r[0], "arguments": r[1]}}]}
        return {"role": "assistant", "content": r if isinstance(r, str) else json.dumps(r)}


class Lab(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.box = Toolbox(self.dir.name, now=dt.datetime(2026, 12, 31, 9), web=[])

    def tearDown(self):
        self.dir.cleanup()

    def test_every_tool_exists(self):
        for name in TOOLS:
            self.assertTrue(callable(getattr(self.box, name)))
            schema(name)

    def test_files_stay_inside(self):
        for path in ("../x.txt", "..\\x.txt", "C:/Windows/x.txt", ".lab/mail.json"):
            self.assertFalse(self.box.run("write_file", {"path": path, "content": "x"})[1], path)
        self.assertTrue(self.box.run("write_file", {"path": "a/b.txt", "content": "hi"})[1])

    def test_scripts_are_fenced(self):
        for code in ("import os", "import subprocess", "open('../x','w')", "eval('1')", "().__class__", "__builtins__", "open('.lab/mail.json')", "while True: pass" if False else "import socket"):
            self.assertFalse(self.box.run("run_python", {"code": code})[1], code)
        self.assertEqual(self.box.run("run_python", {"code": "import math\nprint(math.sqrt(16))"})[0], "4.0")

    def test_clean(self):
        self.assertEqual(clean("list_workouts", {"limit": "3"}), {"limit": 3})
        for name, args in (("nope", {}), ("read_file", {}), ("read_file", {"path": "a", "x": 1}), ("add_job", {"name": "a", "prompt": "b", "time": "9:00", "repeat": "hourly"})):
            with self.assertRaises(ToolError):
                clean(name, args)

    def test_calendar_and_jobs(self):
        self.assertTrue(self.box.run("add_event", {"title": "Gym", "date": "2027-01-02", "start": "9:00", "end": "10:00"})[1])
        self.assertIn("overlaps", self.box.run("add_event", {"title": "Call", "date": "2027-01-02", "start": "09:30", "end": "10:30"})[0])
        self.assertIn("Saturday", self.box.run("list_events", {"from_date": "2027-01-01", "to_date": "2027-01-03"})[0])
        self.assertFalse(self.box.run("add_job", {"name": "x", "prompt": "y", "time": "07:00", "repeat": "weekly"})[1])

    def test_loop_runs_a_tool_and_answers(self):
        answer, info = run(Fake(("add_note", {"text": "milk"}), "Saved."), self.box, "note milk", CONFIGS["native"])
        self.assertEqual((answer, self.box.load("notes")[0]["text"], info["stopped"]), ("Saved.", "milk", "done"))

    def test_json_style(self):
        run(Fake({"tool": "add_note", "args": {"text": "milk"}}, {"tool": "finish", "args": {"answer": "ok"}}), self.box, "note milk", CONFIGS["json"])
        self.assertEqual(len(self.box.load("notes")), 1)

    def test_guard_catches_a_false_claim(self):
        answer, info = run(Fake("I saved the note.", ("add_note", {"text": "milk"}), "Saved."), self.box, "note milk", CONFIGS["guards"])
        self.assertEqual((info["pushes"], len(self.box.load("notes"))), (1, 1))

    def test_smart_tools(self):
        self.box.smart = True
        self.box.run("write_file", {"path": "trip.txt", "content": "Hotel: Pine Lodge"})
        self.assertIn("trip.txt", self.box.run("search_mine", {"query": "hotel"})[0])
        self.assertEqual(self.box.run("run_python", {"code": "x = 2\nx * 3"})[0], "6")
        self.assertEqual(self.box.run("run_python", {"code": "print(5)"})[0], "5")
        self.assertFalse(self.box.run("add_event", {"title": "a", "date": "2026-01-08", "start": "09:00", "end": "10:00"})[1])

    def test_long_files(self):
        self.assertEqual("".join(pieces("ab\n" * 9000)), "ab\n" * 9000)
        self.assertEqual("".join(pieces("x" * 20000)), "x" * 20000)
        self.box.run("write_file", {"path": "a.txt", "content": "word\n" * 2000})
        self.box.model = Fake("NOTHING", "It says 5.", "Five.")
        self.assertEqual(self.box.run("ask_file", {"path": "a.txt", "question": "?"}), ("Five.", True))

    def test_coming_days(self):
        self.assertIn("2027-01-07 = Thursday, next Thursday, a week from today", coming_days(dt.datetime(2026, 12, 31, 9)))

    def test_stops(self):
        _, info = run(Fake(*[("read_file", {"path": "no"})] * 9), self.box, "x", CONFIGS["native"])
        self.assertEqual(info["stopped"], "failures")
        _, info = run(Fake(*[("list_files", {})] * 9), self.box, "x", Config("t", max_steps=5))
        self.assertEqual(info["stopped"], "steps")


if __name__ == "__main__":
    unittest.main()
