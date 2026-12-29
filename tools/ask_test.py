#!/usr/bin/env python3
"""Does the model answer correctly, not just quickly?

Sends one small and two big prompts to any OpenAI-compatible local server (koboldcpp, llama-server, LM Studio ...)
and checks the answers. A broken GPU often shows a normal tokens/s number while it prints garbage.

    python ask_test.py                                  # http://localhost:1234/v1
    python ask_test.py --url http://localhost:8080/v1   # llama-server default
    python ask_test.py --small-only                     # quick check

Python 3.8+, no packages needed. The big prompts need a context of about 16k tokens.
Exit code: 0 = all right, 1 = a wrong answer, 2 = no answer.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request

SMALL = [
    ("arithmetic", "What is 17*3? Reply with only the number.", [r"\b51\b"]),
    ("fact", "What is the capital of France? One word.", [r"(?i)paris"]),
    ("list", "Name three primary colors.", [r"(?i)\bred\b", r"(?i)\bblue\b"]),
]


def big_prompt(records, salt):
    """Ordinary readable text with one fact hidden in the middle."""
    towns = ["Basra", "London", "Leeds", "Mosul", "Bristol", "Najaf"]
    goods = ["dates", "tea", "paper", "copper wire", "rice", "glass"]
    rows = []
    for i in range(records):
        rows.append(f"Record {i + 1}: truck {salt}{i * 7 % 97} carried {goods[i % 6]} "
                    f"from {towns[i % 6]} to {towns[(i * 5 + 1) % 6]}.")
        if i == records // 2:
            rows.append("IMPORTANT NOTE: the secret word of this list is PELICAN.")
    return ("Read this delivery list.\n\n" + "\n".join(rows) + "\n\nNow answer both: 1) What is the secret word of "
            "this list? 2) What is 17*3? Reply in one short sentence.")


def ask(url, model, key, prompt, timeout):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    body = {"model": model, "temperature": 0, "max_tokens": 80, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"] or "", (data.get("usage") or {}).get("prompt_tokens", "?")


def main():
    p = argparse.ArgumentParser(description="Check that a local model answers correctly.")
    p.add_argument("--url", default="http://localhost:1234/v1", help="base URL of the server (default: %(default)s)")
    p.add_argument("--model", default="local-model", help="model name to send (default: %(default)s)")
    p.add_argument("--key", default="", help="API key, if the server wants one")
    p.add_argument("--timeout", type=int, default=1500, help="seconds to wait for one answer (default: %(default)s)")
    p.add_argument("--small-only", action="store_true", help="skip the two big prompts")
    a = p.parse_args()

    tests = list(SMALL)
    if not a.small_only:
        both = [r"(?i)pelican", r"\b51\b"]
        tests += [("big (~6k tokens)", big_prompt(330, "A"), both), ("bigger (~14k tokens)", big_prompt(800, "B"), both)]

    right = wrong = failed = 0
    for name, prompt, wanted in tests:
        t = time.time()
        try:
            answer, n = ask(a.url, a.model, a.key, prompt, a.timeout)
        except urllib.error.HTTPError as e:
            failed += 1
            print(f"[NO ANSWER] {name}: HTTP {e.code} {e.read()[:300].decode(errors='replace')}")
            continue
        except Exception as e:  # noqa: BLE001 - report it and go on with the next prompt
            failed += 1
            print(f"[NO ANSWER] {name}: {type(e).__name__}: {e}")
            continue
        ok = all(re.search(w, answer) for w in wanted)
        right, wrong = right + ok, wrong + (not ok)
        print(f"[{'RIGHT' if ok else 'WRONG'}] {name}: {n} prompt tokens, {time.time() - t:.0f} s")
        print(f"        {' '.join(answer.split())[:160]!r}", flush=True)

    print(f"\nRESULT: {right} right, {wrong} wrong, {failed} without an answer")
    return 2 if failed else 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
