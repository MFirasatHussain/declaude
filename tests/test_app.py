import datetime as dt
import unittest

from lab import voice
from lab.app import due
from lab.connect import events, workouts
from tests.test_lab import Fake

T = dt.datetime


class App(unittest.TestCase):
    def test_due(self):
        job = {"time": "07:30", "repeat": "weekdays", "on": ""}
        self.assertTrue(due(job, T(2026, 12, 31, 7, 29), T(2026, 12, 31, 7, 30)))
        self.assertFalse(due(job, T(2026, 12, 31, 7, 30), T(2026, 12, 31, 7, 31)))
        self.assertFalse(due(job, T(2027, 1, 2, 7, 29), T(2027, 1, 2, 7, 31)))  # Saturday
        self.assertTrue(due({"time": "21:00", "repeat": "once", "on": "2027-01-01"}, T(2027, 1, 1, 20, 59), T(2027, 1, 1, 21, 0)))
        self.assertFalse(due({"time": "08:00", "repeat": "weekly", "on": "sunday"}, T(2026, 12, 31, 7), T(2026, 12, 31, 9)))

    def test_calendar_file(self):
        found, repeating = events("BEGIN:VEVENT\r\nDTSTART;TZID=America/New_York:20270105T150000\r\nDTEND;TZID=America/New_York:20270105T154500\r\nSUMMARY:Dentist\\, Dr\r\n  Lee\r\nEND:VEVENT\r\n"
                                  "BEGIN:VEVENT\nDTSTART;VALUE=DATE:20270108\nRRULE:FREQ=YEARLY\nSUMMARY:Birthday\nEND:VEVENT\n")
        self.assertEqual(found[0], {"id": "c1", "title": "Dentist, Dr Lee", "date": "2027-01-05", "start": "15:00", "end": "15:45"})
        self.assertEqual((found[1]["date"], repeating), ("2027-01-08", 1))

    def test_gym_file(self):
        row = {"title": "Push", "start_time": "29 Dec 2026, 18:05", "exercise_title": "Bench Press", "weight_lbs": "155", "reps": "6"}
        found = workouts([row, {**row, "reps": "5"}, {**row, "reps": ""}])
        self.assertEqual(found, [{"date": "2026-12-29", "name": "Push", "exercises": [{"exercise": "Bench Press", "sets": [[155, 6], [155, 5]]}]}])

    def test_voice_fixes_what_code_finds(self):
        v = {"about": "", "rules": [], "banned": ["heads up"], "signoff": "Best,\nSam", "bullets": "numbers", "examples": []}
        self.assertEqual(len(voice.broken("Heads up:\n- a", v)), 3)
        text, left = voice.write(Fake("Heads up, it broke.\n\nBest,\nSam", "It broke.\n\nBest,\nSam"), "x", v)
        self.assertEqual((text, left), ("It broke.\n\nBest,\nSam", []))

    def test_voice_points_out_made_up_facts(self):
        v = {"signoff": "Best,\nSam"}
        text = "The export works again.\n\n1. I pushed a hotfix this morning.\n2. Can you try it?\n\nBest,\nSam"
        self.assertEqual(voice.made_up(Fake({"1": "new"}), "tell Kim the export works again, ask her to try it", text, v), ["I pushed a hotfix this morning."])
