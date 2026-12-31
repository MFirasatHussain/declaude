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
            f"Don't make up facts, names or dates that aren't given.\n\nWhat to write: {request}")


def write(model, request, voice=None, email=True, fixes=3):
    voice = voice or load()
    messages = [{"role": "user", "content": prompt(request, voice, email)}]
    text = model.chat(messages, think=False)["content"].strip()
    for _ in range(fixes):
        problems = broken(text, voice, email)
        if not problems:
            break
        messages += [{"role": "assistant", "content": text}, {"role": "user", "content": "Fix only these problems and give the whole message again:\n" + "\n".join(f"- {p}" for p in problems)}]
        text = model.chat(messages, think=False)["content"].strip()
    return text, broken(text, voice, email)
