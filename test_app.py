"""Automatic tests. Run with:  python -m pytest

They use a temporary database and don't need the news server.
"""
import io

import pytest

import chat
import database
import fetch
import main

ARTICLE = {"id": "t1", "version": 1, "status": "published", "headline": "News",
           "body": "Veltrix Mobility recalls 100 cars.", "published_at": "2026-10-01T10:00:00+05:30"}
COMPANIES = [{"ticker": "VELM", "name": "Veltrix Mobility", "aliases": ["Veltrix"]}]


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_FILE", str(tmp_path / "test.db"))
    database.reset()
    chat.sessions.clear()


@pytest.fixture
def fake_feed(monkeypatch):
    monkeypatch.setattr(main, "fetch_companies", lambda url: COMPANIES)
    monkeypatch.setattr(main, "fetch_all_articles", lambda url: [ARTICLE, ARTICLE])


def ingest():
    return main.ingest(main.IngestRequest(feed_url="http://feed"))


def test_broken_records_are_rejected():
    records = [ARTICLE, {**ARTICLE, "id": "t2", "headline": ""},
               {**ARTICLE, "id": "t3", "published_at": "05/11/2026"}]
    latest, rejected = fetch.clean_articles(records)
    assert list(latest) == ["t1"]
    assert rejected == ["t2", "t3"]


def test_highest_version_wins():
    latest, _ = fetch.clean_articles([{**ARTICLE, "version": 2}, ARTICLE])
    assert latest["t1"]["version"] == 2


def test_odd_records_do_not_crash():
    latest, _ = fetch.clean_articles([None, "junk", {**ARTICLE, "version": "2"}, ARTICLE])
    assert list(latest) == ["t1"]


def test_half_cut_reply_is_retried(monkeypatch):
    replies = [b'{"articles": [', b'{"ok": true}']
    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(replies.pop(0)))
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    assert fetch.get_json("http://feed") == {"ok": True}


def test_ingest_twice_does_not_duplicate(fake_feed):
    ingest()
    ingest()
    assert database.count("articles") == 1
    assert len(main.timeline("VELM")["events"]) == 1


def test_delete_happens_only_after_yes(fake_feed):
    ingest()
    first = chat.handle("s1", "Delete the Veltrix articles")
    assert first["needs_confirmation"] is True
    assert main.timeline("VELM")["events"]
    chat.handle("s1", "yes")
    assert main.timeline("VELM")["events"] == []


def test_yes_from_another_session_deletes_nothing(fake_feed):
    ingest()
    chat.handle("s1", "Delete the Veltrix articles")
    chat.handle("s2", "yes")
    assert main.timeline("VELM")["events"]


def test_reset_clears_data(fake_feed):
    ingest()
    assert main.reset() == {"status": "ok"}
    assert database.count("articles") == 0
