"""Run our own test cases and write the results to eval_results.md.

    python evaluate.py

Uses a temporary database, so news.db is not touched.
"""
import json
import os
import tempfile

import database

database.DB_FILE = os.path.join(tempfile.mkdtemp(), "eval.db")

import chat
from events import build_sentiment, build_timeline

with open("eval_cases.json", encoding="utf-8") as file:
    cases = json.load(file)


def load(articles):
    database.reset()
    chat.sessions.clear()
    database.save_companies(cases["companies"])
    database.save_articles(articles)


failures = []

article_passed = 0
for case in cases["article_cases"]:
    load(case["articles"])
    problems = []
    if case["events"] is not None:
        got = [{k: e[k] for k in ("event_type", "status", "value")}
               for e in build_timeline(case["ticker"])["events"]]
        if got != case["events"]:
            problems.append(f"events expected {case['events']}, got {got}")
    if case["sentiment"] is not None:
        got = [a["sentiment"] for a in build_sentiment(case["ticker"])["articles"]]
        if got != case["sentiment"]:
            problems.append(f"sentiment expected {case['sentiment']}, got {got}")
    if problems:
        failures.append(f"Article '{case['name']}': " + "; ".join(problems))
    else:
        article_passed += 1

# A little news so the chat has something to talk about
load([{"id": "c1", "headline": "News", "body": "Veltrix Mobility recalls 100 cars.",
       "published_at": "2026-10-01"},
      {"id": "c2", "headline": "News", "body": "Corvia Steel won an order worth 90 crore.",
       "published_at": "2026-10-02"}])

chat_passed = chat_total = 0
for number, conversation in enumerate(cases["chats"]):
    for turn in conversation:
        chat_total += 1
        got = chat.handle(f"eval{number}", turn["message"])
        correct = (got["intent"] == turn["intent"]
                   and got["needs_confirmation"] == turn["confirm"]
                   and (turn["tickers"] is None or sorted(got["tickers"]) == sorted(turn["tickers"])))
        if correct:
            chat_passed += 1
        else:
            failures.append(f"Chat '{turn['message']}': expected {turn['intent']} {turn['tickers']}, "
                            f"got {got['intent']} {got['tickers']}")

lines = ["# Evaluation results", "",
         f"- Article cases passed: {article_passed} of {len(cases['article_cases'])}",
         f"- Chat messages passed: {chat_passed} of {chat_total}",
         "", "## What still fails", ""]
lines += [f"- {failure}" for failure in failures] or ["- No failures in this set"]
report = "\n".join(lines) + "\n"

with open("eval_results.md", "w", encoding="utf-8") as file:
    file.write(report)
print(report)
