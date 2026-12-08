import re
from datetime import date

from database import get_companies, get_published_articles, is_deleted
from understand import analyse, clean_text

SAME_STORY_DAYS = 7   # normal reports of one happening
FOLLOW_UP_DAYS = 30   # corrections and denials can come later
CORRECTION = r"\b(correction|corrected|revised|clarification)\b"


def mentions(ticker):
    """Everything the published articles say about one company, oldest first."""
    if is_deleted(ticker):
        return []
    companies = get_companies()
    found = []
    for article in get_published_articles():
        for result in analyse(article, companies):
            if result["ticker"] == ticker:
                text = clean_text(article["headline"] + " " + article["body"])
                result["article_id"] = article["id"]
                result["date"] = article["published_at"][:10]
                result["is_correction"] = bool(re.search(CORRECTION, text, re.IGNORECASE))
                found.append(result)
    return sorted(found, key=lambda m: (m["date"], m["article_id"]))


def same_event(group, new):
    """Is this new mention about the same happening as the group?"""
    last = group[-1]
    if last["event_type"] != new["event_type"]:
        return False
    gap = (date.fromisoformat(new["date"]) - date.fromisoformat(last["date"])).days
    follow_up = new["is_correction"] or new["status"] == "denied"
    if gap > (FOLLOW_UP_DAYS if follow_up else SAME_STORY_DAYS):
        return False
    if new["event_type"] == "other":  # too vague: join only copied stories
        return new["quote"].replace("(Syndicated) ", "") in [
            m["quote"].replace("(Syndicated) ", "") for m in group]
    if follow_up:
        return True
    # Two different numbers usually means two different happenings
    values = {m["value"] for m in group if m["value"] is not None}
    return new["value"] is None or not values or new["value"] in values


def summarise(group):
    """Turn a group of articles into one event."""
    # A confirmation or denial outweighs a rumour; the latest one wins
    firm = [m["status"] for m in group if m["status"] != "rumour"]
    # A corrected number outweighs the others
    corrected = [m["value"] for m in group if m["is_correction"] and m["value"] is not None]
    values = [m["value"] for m in group if m["value"] is not None]
    return {
        "event_type": group[0]["event_type"],
        "status": firm[-1] if firm else "rumour",
        "value": (corrected or values or [None])[-1],
        "date": group[0]["date"],
        "article_ids": sorted({m["article_id"] for m in group}),
    }


def build_timeline(ticker):
    groups = []
    for mention in mentions(ticker):
        for group in reversed(groups):  # try the newest group first
            if same_event(group, mention):
                group.append(mention)
                break
        else:
            groups.append([mention])
    return {"ticker": ticker, "events": [summarise(g) for g in groups]}


def build_sentiment(ticker):
    return {"ticker": ticker, "articles": [
        {"article_id": m["article_id"], "sentiment": m["sentiment"], "quote": m["quote"]}
        for m in mentions(ticker)]}


if __name__ == "__main__":
    for company in get_companies():
        print(f"\n{company['name']} ({company['ticker']})")
        for event in build_timeline(company["ticker"])["events"]:
            print(" ", event["date"], event["event_type"], event["status"],
                  event["value"], event["article_ids"])
