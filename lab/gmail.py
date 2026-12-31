"""Reads the user's Gmail. Read-only: Google itself refuses anything else, because only that permission is asked for.

python -m lab.gmail              sign in, in the browser
python -m lab.gmail "flight"     search, without the model
python -m lab.gmail --off        sign out and delete the saved sign-in

private/google.json is the app's own id from Google Cloud; private/google-token.json is the saved sign-in. Neither goes in git, and the model never sees them.
"""
import base64
import datetime as dt
import hashlib
import html
import json
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PRIVATE = Path(__file__).resolve().parent.parent / "private"
SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
SIGN_IN, TOKEN, REVOKE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me/"
FILLER = set("a an the my me i is are was of for to in on at from about with and or any all email emails mail mails message messages inbox find search latest recent newest new last today when what who where did do have".split())


class MailError(Exception):
    """A plain message for the user. Never holds an address, a key or a reply from Google."""


def http(url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, body, headers or {}), timeout=20) as r:
        return json.loads(r.read() or b"{}")


class Gmail:
    def __init__(self, folder=PRIVATE, http=http):
        self.client_file, self.token_file, self.http = Path(folder) / "google.json", Path(folder) / "google-token.json", http
        self.key, self.until, self.lock = None, 0, threading.Lock()
        self.ids, self.expired, self.waiting, self.problem = [], False, False, ""

    def status(self):
        return "waiting" if self.waiting else "setup" if not self.client_file.exists() else "off" if not self.token_file.exists() else "expired" if self.expired else "on"

    def client(self):
        try:
            c = json.loads(self.client_file.read_text("utf-8"))["installed"]
            return {"client_id": c["client_id"], "client_secret": c["client_secret"]}
        except (OSError, ValueError, KeyError):
            raise MailError("private/google.json is missing or isn't a desktop app file from Google Cloud.") from None

    # signing in
    def sign_in(self, show=webbrowser.open, wait=300):
        """Google asks the user in their browser, then sends a one-time code to a port that is open only for this."""
        client, got = self.client(), {}
        state, proof = secrets.token_urlsafe(24), secrets.token_urlsafe(64)

        class Back(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
                ours = secrets.compare_digest(q.get("state", "").encode(), state.encode())
                if ours:
                    got.update(q)
                text = "That didn't come from this sign-in." if not ours else "Done. You can close this tab and go back to DeClaude." if "code" in q else "Not connected. You can close this tab."
                self.send_response(200 if ours else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(f"<!DOCTYPE html><title>DeClaude</title><p style='font:18px system-ui;margin:3em'>{text}".encode())

        self.waiting, self.problem = True, ""
        try:
            with HTTPServer(("127.0.0.1", 0), Back) as server:
                back = f"http://127.0.0.1:{server.server_address[1]}"
                show(SIGN_IN + "?" + urllib.parse.urlencode({
                    "client_id": client["client_id"], "redirect_uri": back, "response_type": "code", "scope": SCOPE, "state": state, "access_type": "offline", "prompt": "consent",
                    "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode(), "code_challenge_method": "S256"}))
                server.timeout, end = 1, time.time() + wait
                while not got and time.time() < end:
                    server.handle_request()
            if "code" not in got:
                raise MailError("Google sign-in was cancelled." if got else "Google sign-in took too long.")
            reply = self.token({**client, "code": got["code"], "code_verifier": proof, "grant_type": "authorization_code", "redirect_uri": back})
            if set(reply.get("scope", "").split()) != {SCOPE} or "refresh_token" not in reply:
                raise MailError("Google didn't give read-only Gmail access. Try again and tick the Gmail box.")
            self.token_file.write_text(json.dumps({"refresh_token": reply["refresh_token"]}), "utf-8")
            self.keep(reply)
        except MailError as e:
            self.problem = str(e)
            raise
        finally:
            self.waiting = False

    def token(self, data):
        try:
            return self.http(TOKEN, data)
        except urllib.error.HTTPError as e:
            if e.code in (400, 401):
                self.expired = True
                raise MailError("The Google sign-in has run out. Connect Gmail again in the Email tab.") from None
            raise MailError(f"Google gave an error ({e.code}).") from None
        except (OSError, ValueError):
            raise MailError("Can't reach Google. Check the internet connection.") from None

    def keep(self, reply):
        self.key, self.until, self.expired = reply["access_token"], time.time() + reply.get("expires_in", 3600) - 60, False

    def sign_out(self):
        try:
            self.http(REVOKE, {"token": json.loads(self.token_file.read_text("utf-8"))["refresh_token"]})
        except (OSError, ValueError, KeyError):
            pass  # the saved sign-in is deleted here either way
        self.token_file.unlink(missing_ok=True)
        self.key, self.ids, self.expired = None, [], False

    # reading
    def get(self, path, again=True, **params):
        with self.lock:
            if not self.key or time.time() > self.until:
                if not self.token_file.exists():
                    raise MailError("Gmail isn't connected.")
                self.keep(self.token({**self.client(), "refresh_token": json.loads(self.token_file.read_text("utf-8"))["refresh_token"], "grant_type": "refresh_token"}))
            key = self.key
        try:
            return self.http(API + path + "?" + urllib.parse.urlencode(params, doseq=True), None, {"Authorization": "Bearer " + key})
        except urllib.error.HTTPError as e:
            if e.code == 401 and again:
                self.key = None
                return self.get(path, False, **params)
            raise MailError({403: "Google refused. The Gmail API may be off for this project, or it is asked too often.", 404: "That email isn't there any more.", 429: "Google says too many requests. Try again in a minute."}.get(e.code, f"Gmail gave an error ({e.code}).")) from None
        except (OSError, ValueError):
            raise MailError("Can't reach Gmail. Check the internet connection.") from None

    def short(self, id):
        """m1, m2 and so on: a small model copies those without mistakes."""
        if id not in self.ids:
            self.ids.append(id)
        return f"m{self.ids.index(id) + 1}"

    def search(self, query, most=8):
        """Gmail wants every word to match. If nothing does, any of the words will do, and the best matches come first."""
        want = {w for w in re.findall(r"\w+", re.sub(r"\S+:\S*", " ", query.lower())) if w not in FILLER and len(w) > 1}
        if not want and ":" not in query:  # "recent emails" means the newest ones, not emails with those words
            query = "in:inbox"
        found = self.get("messages", q=query, maxResults=most).get("messages", [])
        loose = not found and len(re.findall(r"\w+", query)) > 1 and want
        if loose:
            keep = " ".join(re.findall(r"\b(?:from|to|subject|after|before|newer_than|older_than|has|in):\S+", query))
            found = self.get("messages", q=(keep + " {" + " ".join(sorted(want)) + "}").strip(), maxResults=25).get("messages", [])
        with ThreadPoolExecutor(6) as pool:
            mails = list(pool.map(lambda m: self.head(m["id"]), found))
        if loose:
            mails.sort(key=lambda m: -sum(w in f"{m['from']} {m['subject']} {m['snippet']}".lower() for w in want))
        return [{**m, "id": self.short(m["id"])} for m in mails[:most]]

    def head(self, id):
        return self.shape(self.get("messages/" + id, format="metadata", metadataHeaders=["From", "To", "Subject", "Date"]))

    def shape(self, m):
        h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
        return {"id": m["id"], "from": h.get("from", "(unknown)"), "to": h.get("to", ""), "subject": h.get("subject", "(no subject)"),
                "date": f"{dt.datetime.fromtimestamp(int(m.get('internalDate', 0)) / 1000):%Y-%m-%d %H:%M}", "snippet": tidy(html.unescape(m.get("snippet", "")))}

    def read(self, id):
        if not re.fullmatch(r"m\d+", id) or not 0 < int(id[1:]) <= len(self.ids):
            raise MailError("No email has that id. Use search_mail to find it.")
        m = self.get("messages/" + self.ids[int(id[1:]) - 1], format="full")
        plain, page, files = [], [], []

        def walk(p):
            if p.get("filename"):
                files.append(p["filename"])
            elif data := p.get("body", {}).get("data"):
                kind = p.get("mimeType", "")
                if kind in ("text/plain", "text/html"):
                    (plain if kind == "text/plain" else page).append(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace"))
            for q in p.get("parts", []):
                walk(q)
        walk(m.get("payload", {}))
        text = tidy("\n".join(plain))
        if len(text) < 40 and page:  # some senders put nothing useful in the plain version
            text = tidy(untag("\n".join(page)))
        return {**self.shape(m), "id": id, "body": text or "(no text)", "files": files}


def untag(page):
    page = re.sub(r"(?is)<(script|style|head|title)\b.*?</\1>|<!--.*?-->", " ", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\b[^>]*>|</(p|div|tr|li|h\d)>", "\n", page)))


def tidy(text):
    """Drops invisible padding, long tracking links and empty lines, which would fill up a small model."""
    text = re.sub(r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]", "", text)
    text = re.sub(r"https?://\S{60,}", "[link]", text)
    return "\n".join(l for l in (re.sub(r"\s+", " ", l).strip() for l in text.splitlines()) if l)


def main():
    mail, args = Gmail(), sys.argv[1:]
    try:
        if args == ["--off"]:
            mail.sign_out()
            print("Signed out.")
        elif args:
            for m in mail.search(" ".join(args)):
                print(f"{m['date']}  {m['from']}\n    {m['subject']}")
        else:
            print("Google opens in your browser. Pick your account and allow read-only Gmail.")
            mail.sign_in()
            print("Connected, read-only.")
    except MailError as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
