import datetime as dt
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from lab import gui, sample
from lab.gmail import Gmail
from tests.test_lab import Fake

NO = {k: False for k in __import__("lab.harness", fromlist=["PERMITS"]).PERMITS}


class Gui(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name) / "w"
        sample.fill(self.root)

    def tearDown(self):
        self.dir.cleanup()

    def app(self, *replies):
        return gui.App(self.root, Fake(*replies), gmail=Gmail(self.dir.name))  # an empty folder, so never the real inbox

    def done(self, app, until=lambda a: not a.busy):
        end = time.time() + 5
        while not until(app):
            self.assertLess(time.time(), end, "took too long")
            time.sleep(.01)

    def test_shows_what_really_changed(self):
        app = self.app({**NO, "save_note": True}, ("add_note", {"text": "Gate code 4417"}), "Saved.")
        self.assertTrue(app.ask("Note that the gate code is 4417"))
        self.done(app)
        self.assertEqual(app.chat[-1]["changed"], ["New note: Gate code 4417"])
        app = self.app({**NO}, "I moved your dentist.", "I moved your dentist.", "I moved your dentist.")
        app.ask("Move the dentist")
        self.done(app)
        self.assertEqual(app.chat[-1]["changed"], [])  # it claims a change, but there was none

    def test_unasked_change_waits_for_the_user(self):
        for yes in (False, True):
            app = self.app(NO, ("add_note", {"text": "claimed"}), "Done.", "Done.", "Done.")
            before = len(app.box().load("notes"))
            app.ask("Read the email from deals")
            self.done(app, lambda a: a.question)
            app.answer("wrong id", True)
            self.assertTrue(app.question)
            app.answer(app.question["id"], yes)
            self.done(app)
            self.assertEqual(len(app.box().load("notes")) - before, int(yes))

    def test_asks_once_and_says_where_it_came_from(self):
        app = self.app(NO, ("read_mail", {"id": "m3"}), ("delete_event", {"id": "e1"}), ("delete_event", {"id": "e2"}), "I left your calendar alone.")
        app.ask("Read the email from deals")
        self.done(app, lambda a: a.question)
        self.assertEqual((app.question["text"], app.question["outside"]), ("delete “Net session” from your calendar", True))
        app.answer(app.question["id"], False)
        self.done(app)  # the second delete is refused without asking again
        self.assertIn("You didn't allow it to delete", app.chat[-1]["steps"][-1]["text"])
        self.assertEqual((app.chat[-1]["changed"], len(app.box().load("events"))), ([], 4))

    def test_stop_while_waiting(self):
        app = self.app(NO, ("add_note", {"text": "x"}), "Done.")
        app.ask("Hello")
        self.done(app, lambda a: a.question)
        self.assertFalse(app.ask("Another"))  # one at a time
        app.stop()
        self.done(app)
        self.assertEqual((app.chat[-1]["text"], len(app.box().load("notes"))), ("Stopped.", 3))

    def test_reminders(self):
        app = self.app(NO, "You have 2 things on.")
        app.box().save("jobs", [{"name": "stretch", "prompt": "Remind me to stretch", "time": "07:30", "repeat": "once", "on": "2027-01-01"},
                                {"name": "day", "prompt": "Summarize my calendar", "time": "07:30", "repeat": "daily", "on": ""}])
        app.remind(dt.datetime(2027, 1, 1, 7, 29), dt.datetime(2027, 1, 1, 7, 31))
        self.assertEqual([m["text"] for m in app.chat], ["Reminder: stretch", "You have 2 things on."])
        self.assertEqual([j["name"] for j in app.box().load("jobs")], ["day"])
        self.assertTrue(app.turn.acquire(blocking=False))

    def test_simple_reminder_does_not_wait(self):
        app = self.app()
        app.box().save("jobs", [{"name": "mom", "prompt": "Remind me to call mom", "time": "07:30", "repeat": "daily", "on": ""}])
        app.turn.acquire()  # a request is running
        app.remind(dt.datetime(2027, 1, 1, 7, 29), dt.datetime(2027, 1, 1, 7, 31))
        self.assertEqual(app.chat[-1]["text"], "Reminder: call mom")

    def test_reset_is_only_for_the_sample(self):
        app = self.app()
        app.box().save("notes", [{"text": "mine", "date": "2027-01-01"}])
        self.assertFalse(app.reset())
        self.assertEqual(app.box().load("notes")[0]["text"], "mine")

    def test_other_websites_are_kept_out(self):
        server = gui.Server(("127.0.0.1", 0), None)
        port = server.server_address[1]
        app = self.app()
        server.RequestHandlerClass = gui.handler(app, port, "secret")
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def code(path, body=None, **headers):
            r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode() if body is not None else None, headers)
            try:
                with urllib.request.urlopen(r, timeout=5) as reply:
                    return reply.status
            except urllib.error.HTTPError as e:
                return e.code
        self.assertEqual(code("/"), 200)
        self.assertEqual(code("/", Host="evil.example"), 404)
        self.assertEqual(code("/api/look"), 404)
        self.assertEqual(code("/api/look", **{"X-Token": "secret"}), 200)
        self.assertEqual(code("/api/clear", {}), 403)
        self.assertEqual(code("/api/clear", {"token": "secret"}, Host="evil.example"), 403)
        self.assertEqual(code("/api/clear", {"token": "secret"}), 200)
        server.shutdown()
        server.server_close()

    def test_phone_only_for_the_owner(self):
        server = gui.Server(("127.0.0.1", 0), None)
        port, app = server.server_address[1], self.app()
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def code(path="/api/look", body=None, **headers):
            headers = {"X-Token": "secret", **{k.replace("_", "-"): v for k, v in headers.items()}}
            try:
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", body, headers), timeout=5) as reply:
                    return reply.status
            except urllib.error.HTTPError as e:
                return e.code
        me, name = {"Tailscale_User_Login": "Me@example.com"}, "laptop.tail1.ts.net"
        server.RequestHandlerClass = gui.handler(app, port, "secret", (name, "me@example.com"))
        self.assertEqual(code(Host=name, **me), 200)
        self.assertEqual(code("/app.webmanifest", Host=name, **me), 200)
        self.assertEqual((code("/api/key", Host=name, X_App="1", **me), code("/api/key", Host=name, **me), code("/api/key", Host=name, X_App="1")), (200, 404, 404))
        self.assertEqual(code(Host=name), 404)  # nobody named, as with a public visitor
        self.assertEqual(code(Host=name, Tailscale_User_Login="other@example.com"), 404)
        self.assertEqual(code(Host="evil.example", **me), 404)
        self.assertEqual(code(Host=f"127.0.0.1:{port}", X_Forwarded_For="100.64.0.9"), 404)  # someone else on the network, claiming to be local
        self.assertEqual(code(Host=name, X_Token="guess", **me), 404)
        code("/api/quit", b'{"token": "secret"}', Host=name, **me)
        self.assertFalse(app.quitting)  # only this computer can turn it off
        code("/api/quit", b'{"token": "secret"}')
        self.assertTrue(app.quitting)
        server.RequestHandlerClass = gui.handler(app, port, "secret")
        self.assertEqual(code(Host=name, **me), 404)  # not set up
        server.shutdown()
        server.server_close()
