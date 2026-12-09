import http.client
import json
import time
import urllib.error
import urllib.request
from datetime import datetime


def get_json(url):
    """Ask the news server for one thing. Try up to 5 times."""
    request = urllib.request.Request(url, headers={"X-Api-Key": "demo-key"})
    for attempt in range(1, 6):
        wait = 1
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 429:  # "slow down"
                wait = int(error.headers.get("Retry-After", 1))
            elif error.code < 500:  # our mistake, retrying won't help
                raise
            print(f"Try {attempt}: server said {error.code}")
        except (OSError, http.client.HTTPException, ValueError) as error:
            # too slow, connection problem or half-cut reply
            print(f"Try {attempt}: {type(error).__name__}")
        time.sleep(wait)
    raise RuntimeError(f"Gave up on {url}")


def fetch_all_articles(feed_url):
    """Collect every bundle of news."""
    articles = []
    url = f"{feed_url}/v1/news"
    while True:
        data = get_json(url)
        articles.extend(data["articles"])
        cursor = data["next_cursor"]
        if cursor is None:
            return articles
        url = f"{feed_url}/v1/news?cursor={cursor}"

def fetch_companies(feed_url):
    """Get the list of companies."""
    return get_json(f"{feed_url}/v1/companies")["companies"]

def is_valid(article):
    """Check one record against the rules in API_CONTRACT.md."""
    for field in ["id", "headline", "body"]:
        value = article.get(field)
        if not isinstance(value, str) or not value.strip():
            return False
    try:
        datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError):
        return False
    return True


def clean_articles(records):
    """Reject broken records and keep the highest version of each ID."""
    latest = {}
    rejected = []
    for article in records:
        if not isinstance(article, dict):
            continue  # not even a record
        if not isinstance(article.get("version", 1), int):
            article = {**article, "version": 1}  # unreadable version number
        if not is_valid(article):
            article_id = article.get("id")
            if article_id and article_id not in rejected:
                rejected.append(article_id)
            continue
        old = latest.get(article["id"])
        if old is None or article.get("version", 1) > old.get("version", 1):
            latest[article["id"]] = article
    return latest, rejected


if __name__ == "__main__":
    records = fetch_all_articles("http://localhost:9000")
    latest, rejected = clean_articles(records)
    print("Records received:", len(records))
    print("Good articles:", len(latest))
    print("Rejected:", rejected)
    print("n006 version:", latest["n006"]["version"])
    print("n010 status:", latest["n010"]["status"])