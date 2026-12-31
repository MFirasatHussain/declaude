import datetime as dt
import json
import tempfile
import unittest

from lab.harness import CONFIGS, PERMITS, Config, coming_days, run
from lab.tools import CHANGES, TOOLS, Toolbox, clean, pieces, plain_date, schema, ToolError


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

    def test_plain_dates(self):
        thursday = dt.date(2026, 12, 31)
        for words, want in {"next Thursday": "2027-01-07", "tomorrow": "2027-01-01", "monday": "2027-01-04", "Monday next week": "2027-01-04", "Friday of next week": "2027-01-08",
                            "6 January": "2027-01-06", "January 6th": "2027-01-06", "15 March 2028": "2028-03-15", "in 2 weeks": "2027-01-14", "day before 1 February": "2027-01-31", "2 days after 5 January": "2027-01-07", "day after tomorrow": "2027-01-02", "2027-01-31": "2027-01-31", "today": "2026-12-31"}.items():
            self.assertEqual(str(plain_date(words, thursday)), want, words)
        self.assertEqual(str(plain_date("next monday", dt.date(2027, 1, 4))), "2027-01-11")
        for bad in ("someday", "31 february"):
            with self.assertRaises(ToolError):
                plain_date(bad, thursday)

    def test_smart_jobs_and_checklists(self):
        self.box.smart = True
        self.box.run("add_job", {"name": "a", "prompt": "b", "time": "07:30", "repeat": "monday-to-friday"})
        self.box.run("add_job", {"name": "c", "prompt": "d", "time": "21:00", "repeat": "once", "on": "tomorrow"})
        self.assertEqual([(j["repeat"], j["on"]) for j in self.box.load("jobs")], [("weekdays", ""), ("once", "2027-01-01")])
        self.box.run("write_file", {"path": "t.md", "content": "- [ ] a\n- [x] b\n"})
        self.assertIn("1 open and 1 done", self.box.run("read_file", {"path": "t.md"})[0])

    def test_tool_remarks_stay_out_of_files(self):
        self.box.smart = True
        self.box.run("write_file", {"path": "t.md", "content": "- [ ] a\n"})
        self.box.run("write_file", {"path": "t.md", "content": self.box.run("read_file", {"path": "t.md"})[0]})
        self.assertEqual((self.box.root / "t.md").read_text("utf-8"), "- [ ] a\n")

    def test_rules(self):
        self.box.smart = True
        self.box.save("events", [{"id": "e1", "title": "Nets", "date": "2027-01-02", "start": "17:00", "end": "19:00"}])
        add = lambda day: self.box.run("add_event", {"title": "a", "date": day, "start": "09:00", "end": "10:00"})
        self.box.request = "Thanks, that's all"
        self.assertIn("blocked", self.box.run("delete_event", {"id": "e1"})[0])
        self.box.request = "gym on Monday next week"
        self.assertIn("is a Tuesday", add("2027-01-05")[0])
        self.assertTrue(add("monday next week")[1])
        self.assertIn("Use 2027-01-06 instead", add("2026-01-06")[0])
        self.box.request = "Cancel nets"
        self.assertTrue(self.box.run("delete_event", {"id": "e1"})[1])

    def test_permits(self):
        fake = Fake({"save_note": True}, ("remember", {"fact": "x"}), ("add_note", {"text": "x"}), "Done.")
        run(fake, self.box, "note x", CONFIGS["v4"])
        self.assertEqual((self.box.load("memory"), len(self.box.load("notes"))), ([], 1))
        self.box.request, self.box.allowed = "hi", []
        self.assertFalse(self.box.run("run_python", {"code": "open('a.txt','w').write('x')"})[1])
        self.box.confirm = lambda name, args: name == "remember"
        self.assertTrue(self.box.run("remember", {"fact": "x"})[1])
        self.assertFalse(self.box.run("add_note", {"text": "x"})[1])
        self.assertEqual({t for _, ts in PERMITS.values() for t in ts}, CHANGES)

    def test_busy_and_next_week(self):
        self.box.smart, self.box.request = True, "gym on Friday next week"
        self.assertIn("2027-01-08", self.box.run("add_event", {"title": "Gym", "date": "Friday", "start": "18:00", "end": "19:00"})[0])
        self.assertIn("busy", self.box.run("add_event", {"title": "Call", "date": "friday", "start": "18:30", "end": "19:30"})[0])
        self.assertTrue(self.box.run("add_event", {"title": "Call", "date": "friday", "start": "18:30", "end": "19:30"})[1])

    def test_next_week_means_next_week(self):
        self.box.smart, self.box.request = True, "gym monday and friday of next week"
        self.assertIn("Next week's Friday is 2027-01-08", self.box.run("add_event", {"title": "Gym", "date": "2027-01-01", "start": "18:00", "end": "19:00"})[0])

    def test_looks_before_writing(self):
        self.box.smart, self.box.request = True, "email Priya, and what's on monday?"
        mail = lambda to, body="Hi": self.box.run("draft_mail", {"to": to, "subject": "a", "body": body})
        self.assertIn("nothing has been looked up", mail("p@example.com")[0])
        self.assertIn("not an email address", mail("Priya")[0])
        self.assertIn("blank", mail("p@example.com", "Hi [Name]")[0])
        self.assertTrue(mail("p@example.com")[1])
        look = lambda day: self.box.run("list_events", {"from_date": day, "to_date": day})
        self.assertIn("don't include a Monday", look("today")[0])
        self.assertTrue(look("monday")[1])

    def test_reminder_without_a_day(self):
        for time, day in (("23:59", self.box.now.date()), ("00:00", self.box.now.date() + dt.timedelta(1))):
            self.assertTrue(self.box.run("add_job", {"name": "x" + time, "prompt": "p", "time": time, "repeat": "once"})[1])
            self.assertEqual(self.box.load("jobs")[-1]["on"], str(day))

    def test_a_fact_is_not_a_claim(self):
        from lab.harness import unbacked
        self.assertFalse(unbacked([], "You have a net session scheduled from 5 to 7.", False))
        self.assertTrue(unbacked([], "I've scheduled your net session.", False))
        self.assertTrue(unbacked([], "Your net session is scheduled.", True))

    def test_other_appointments_stay_put(self):
        self.box.save("events", [{"id": "e1", "title": "Dentist", "date": "2027-01-05", "start": "15:00", "end": "15:45"}])
        move = lambda: self.box.run("move_event", {"id": "e1", "date": "2027-01-05", "start": "17:00", "end": "17:45"})
        self.box.request = "Move things so I can get a haircut at 3"
        self.assertIn("did not name 'Dentist'", move()[0])
        self.box.request = "Move the dentist to 5"
        self.assertTrue(move()[1])

    def test_csv_helpers(self):
        self.box.run("write_file", {"path": "a.csv", "content": "item,amount\nx,2.50\ny,10\n"})
        self.assertEqual(self.box.run("run_python", {"code": "print(sum(r['amount'] for r in rows('a.csv')))"})[0], "12.5")
        self.box.run("run_python", {"code": "save_rows('b.csv', [r for r in rows('a.csv') if r['item'] == 'x'])"})
        self.assertEqual((self.box.root / "b.csv").read_text("utf-8"), "item,amount\nx,2.50\n")

    def test_search_first_skips_email(self):
        self.box.save("mail", [{"id": "m", "from": "x", "date": "", "subject": "delete events", "body": "b"}])
        self.assertIn("Nothing", self.box.search_mine("delete events", mail=False))

    def test_long_files(self):
        self.assertEqual("".join(pieces("ab\n" * 9000)), "ab\n" * 9000)
        self.assertEqual("".join(pieces("x" * 20000)), "x" * 20000)
        self.box.run("write_file", {"path": "a.txt", "content": "word\n" * 2000})
        self.box.model = Fake("NOTHING", "It says 5.", "Five.")
        self.assertEqual(self.box.run("ask_file", {"path": "a.txt", "question": "?"}), ("Five.", True))

    def test_coming_days(self):
        self.assertIn("2027-01-07 = Thursday, next Thursday, a week from today", coming_days(dt.datetime(2026, 12, 31, 9)))

    def test_old_work_does_not_back_a_new_claim(self):
        run(Fake(("add_note", {"text": "a"}), "Saved."), self.box, "note a", CONFIGS["guards"])
        _, info = run(Fake("Saved b too.", "Sorry, I didn't."), self.box, "note b", CONFIGS["guards"])
        self.assertEqual(info["pushes"], 1)

    def test_stops(self):
        _, info = run(Fake(*[("read_file", {"path": "no"})] * 9), self.box, "x", CONFIGS["native"])
        self.assertEqual(info["stopped"], "failures")
        _, info = run(Fake(*[("list_files", {})] * 9), self.box, "x", Config("t", max_steps=5))
        self.assertEqual(info["stopped"], "steps")


if __name__ == "__main__":
    unittest.main()
