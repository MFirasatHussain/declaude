import datetime as dt
import unittest

from lab import voice
from lab.app import due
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

    def test_voice_fixes_what_code_finds(self):
        v = {"about": "", "rules": [], "banned": ["heads up"], "signoff": "Best,\nSam", "bullets": "numbers", "examples": []}
        self.assertEqual(len(voice.broken("Heads up:\n- a", v)), 3)
        text, left = voice.write(Fake("Heads up, it broke.\n\nBest,\nSam", "It broke.\n\nBest,\nSam"), "x", v)
        self.assertEqual((text, left), ("It broke.\n\nBest,\nSam", []))
