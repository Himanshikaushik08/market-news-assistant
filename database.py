import json
import sqlite3
from contextlib import contextmanager

DB_FILE = "news.db"


@contextmanager
def connect():
    """Open the notebook, save the changes, then close it."""
    connection = sqlite3.connect(DB_FILE)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def create_tables():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS companies (
            ticker TEXT PRIMARY KEY, name TEXT, aliases TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY, version INTEGER, status TEXT,
            headline TEXT, body TEXT, source TEXT, published_at TEXT)""")
        db.execute("CREATE TABLE IF NOT EXISTS deleted (ticker TEXT PRIMARY KEY)")


def save_companies(companies):
    with connect() as db:
        for company in companies:
            db.execute(
                "INSERT OR REPLACE INTO companies VALUES (?, ?, ?)",
                (company["ticker"], company["name"], json.dumps(company.get("aliases", []))),
            )


def save_articles(articles):
    """Add new articles. Replace an old one only if the version isn't older."""
    with connect() as db:
        for a in articles:
            db.execute(
                """INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       version = excluded.version, status = excluded.status,
                       headline = excluded.headline, body = excluded.body,
                       source = excluded.source, published_at = excluded.published_at
                   WHERE excluded.version >= articles.version""",
                (a["id"], a.get("version", 1), a.get("status", "published"),
                 a["headline"], a["body"], a.get("source"), a["published_at"]),
            )


def count(table):
    if table not in ("companies", "articles"):
        raise ValueError("unknown table")
    with connect() as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def get_companies():
    with connect() as db:
        rows = db.execute("SELECT ticker, name, aliases FROM companies").fetchall()
    return [{"ticker": t, "name": n, "aliases": json.loads(a)} for t, n, a in rows]


def get_published_articles():
    """Withdrawn articles are left out."""
    with connect() as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT * FROM articles WHERE status = 'published' ORDER BY id").fetchall()
    return [dict(row) for row in rows]


def delete_company(ticker):
    """Hide one company's news. Other companies keep their data."""
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO deleted VALUES (?)", (ticker,))


def is_deleted(ticker):
    with connect() as db:
        row = db.execute("SELECT 1 FROM deleted WHERE ticker = ?", (ticker,)).fetchone()
    return row is not None


def reset():
    """Forget everything."""
    create_tables()
    with connect() as db:
        db.execute("DELETE FROM companies")
        db.execute("DELETE FROM articles")
        db.execute("DELETE FROM deleted")


if __name__ == "__main__":
    from fetch import clean_articles, fetch_all_articles, fetch_companies

    feed_url = "http://localhost:9000"
    create_tables()
    save_companies(fetch_companies(feed_url))
    latest, rejected = clean_articles(fetch_all_articles(feed_url))
    save_articles(latest.values())
    print("Companies saved:", count("companies"))
    print("Articles saved:", count("articles"))
    print("Rejected:", rejected)
