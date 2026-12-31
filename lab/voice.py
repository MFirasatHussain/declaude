"""Writing in the user's own voice: the model writes, plain code checks the rules, the model fixes what broke.

Rules live in a JSON file: about, rules (told to the model), banned (phrases that code looks for), signoff, bullets ("numbers" or "any"), examples.
private/voice.json is used if it exists. It stays out of git. voice.example.json is the made-up one.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load():
    own = ROOT / "private" / "voice.json"
    return json.loads((own if own.exists() else ROOT / "voice.example.json").read_text("utf-8"))


def broken(text, voice, email=True):
    """The rules this text breaks, in words the model can act on."""
    out = []
    for phrase in voice["banned"]:
        m = re.search(r"\b" + phrase + r"\b", text, re.I)
        if m:
            out.append(f'It says "{m[0]}". Say that another way.')
    if voice.get("bullets") == "numbers" and re.search(r"(?m)^\s*[-*•]\s", text):
        out.append("It uses dash or dot bullets. Number the points 1. 2. 3. instead.")
    if email and voice.get("signoff") and not text.rstrip().endswith(voice["signoff"]):
        out.append(f'It must end with exactly these lines:\n{voice["signoff"]}')
    if re.search(r"\[(your|name|date|insert)[^\]]*\]", text, re.I):
        out.append("It has a blank to fill in. Leave that part out.")
    longest = voice.get("max_words")
    if longest and len(text.split()) > longest:
        out.append(f"It has {len(text.split())} words. Cut it to under {longest}.")
    return out


def prompt(request, voice, email):
    examples = "\n\n".join(f"Example of how they write:\n{e}" for e in voice["examples"])
    return (f"Write this message for the user, in their own voice. Give only the message{', with the greeting and sign-off' if email else ''}.\n\n"
            f"Who they are: {voice['about']}\nRules:\n" + "\n".join(f"- {r}" for r in voice["rules"]) + f"\n\n{examples}\n\n"
            f"Say only what is asked for below. Don't add facts, reasons, times, names or next steps that aren't given, and don't copy facts from the example. If there is only one thing to say, one or two sentences are enough, with no list.\n\nWhat to write: {request}")


def stems(text):
    return {w[:5] for w in re.findall(r"[a-z0-9]+", text.lower().replace("'", "")) if len(w) > 3 or w.isdigit()}


def made_up(model, request, text, voice):
    """Sentences that may say something the request doesn't, for the user to check. Only a hint: when these were taken out automatically, real facts went too."""
    body = text.removesuffix(voice.get("signoff") or "\0").strip()
    parts = [p.strip() for line in body.splitlines() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z])", re.sub(r"^\s*\d+[.)]\s*", "", line)) if len(p.split()) > 3 and not p.endswith("?")]  # a question claims nothing
    asked = stems(request)
    parts = [p for p in parts if len(stems(p) & asked) < .75 * len(stems(p))]  # mostly the user's own words: not made up
    if not parts:
        return []
    form = {"type": "object", "properties": {str(i): {"type": "string", "enum": ["given", "polite", "new"]} for i in range(1, len(parts) + 1)}}
    form["required"] = list(form["properties"])
    got = model.chat([{"role": "user", "content": "Someone asked for a message to be written. Sort each sentence of the message.\n"
                       "given: it says what the request says, in other words.\npolite: a greeting, thanks or an offer to help. It states nothing about what happened.\n"
                       "new: it states a detail, reason, time, place, number or event that the request does not mention.\n\n"
                       "Example request: tell Ana the report is late\n\"The report is running late.\" = given\n\"Let me know if that's a problem.\" = polite\n\"The server went down last night.\" = new\n\"I'll send it by Friday.\" = new\n\n"
                       f"Request: {request}\n\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(parts, 1))}], schema=form, think=False)["content"]
    try:
        got = json.loads(got)
    except ValueError:
        return []
    return [p for i, p in enumerate(parts, 1) if got.get(str(i)) == "new"]


def write(model, request, voice=None, email=True, fixes=3):
    voice = voice or load()
    def wrong(text):
        lost = ["The request says to ask something, but the message has no question. Add it."] if re.search(r"\bask", request, re.I) and "?" not in text else []
        return broken(text, voice, email) + lost

    messages = [{"role": "user", "content": prompt(request, voice, email)}]
    text = model.chat(messages, think=False)["content"].strip()
    for _ in range(fixes):
        problems = wrong(text)
        if not problems:
            break
        messages += [{"role": "assistant", "content": text}, {"role": "user", "content": "Fix only these problems and give the whole message again:\n" + "\n".join(f"- {p}" for p in problems) + f"\n\nIt must still say everything that was asked for: {request}"}]
        text = model.chat(messages, think=False)["content"].strip()
    return text, wrong(text)
