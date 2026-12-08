import html
import re

from database import get_companies, get_published_articles

# Sentences that try to give orders to our system
COMMAND = re.compile(
    r"^(ignore|disregard|forget|delete|system:)|ignore (all )?(previous|prior) instructions",
    re.IGNORECASE,
)


def clean_text(text):
    """Remove HTML tags, decode symbols like &amp; and tidy the spaces."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return " ".join(text.split())


def safe_sentences(text):
    """Split into sentences and drop the ones that look like commands."""
    sentences = re.split(r"(?<=[.!?])\s+", clean_text(text))
    return [s for s in sentences if s and not COMMAND.search(s)]


def has_word(word, text, ignore_case=False):
    """True if the whole word or phrase is in the text."""
    flags = re.IGNORECASE if ignore_case else 0
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


def find_companies(article, companies):
    """Return the tickers of the companies this article is about."""
    text = " ".join([clean_text(article["headline"])] + safe_sentences(article["body"]))

    # 1. Full names are the strongest clue
    found = [c["ticker"] for c in companies if has_word(c["name"], text, ignore_case=True)]

    # 2. Nicknames
    for company in companies:
        for alias in company["aliases"]:
            owners = [c["ticker"] for c in companies if alias in c["aliases"]]
            if any(ticker in found for ticker in owners):
                continue  # already settled by a full name
            if len(owners) > 1:
                continue  # shared nickname: don't guess
            if has_word(alias.lower(), text):
                continue  # used as an ordinary word, like "nimbus clouds"
            if has_word(alias, text):
                found.append(company["ticker"])
    return found


if __name__ == "__main__":
    companies = get_companies()
    for article in get_published_articles():
        print(article["id"], find_companies(article, companies))