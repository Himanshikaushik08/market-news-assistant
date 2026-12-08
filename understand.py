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

# Checked from top to bottom: the first match wins
EVENT_PATTERNS = [
    ("recall", r"\brecall(s|ed|ing)?\b"),
    ("fire", r"\bfire\b|\bblaze\b|\baag\b"),
        ("layoffs", r"\blay(s|ing)? ?offs?\b|\blaid off\b|\bjob cuts?\b|\bchhatni\b|\blet(s|ting)? go of\b|\bretrench\w*|\bnaukri se nikal\w*"),
    ("acquisition", r"\bacqui(re|res|red|ring|sition)\b|\btakeover\b|\bbuy(s|ing)? .*\b(firm|company|maker)\b"),
    ("regulatory", r"\bregulat(or|ory)\b|\bprobe\b|\bpenalty\b|\bapproval\b"),
    ("order_win", r"\b(won|wins|bags|bagged|secured|signed)\b.*\b(order|contract|deal)\b|\bsupply deal\b|\border worth\b"),
    ("results", r"\b(profit|quarterly results|earnings|munafa)\b|\brevenue (rose|fell|grew|of|up|down)\b"),
]
DENIED = r"\b(deny|denies|denied|baseless|no truth|khandan)\b"
RUMOUR = (r"\b(people familiar|sources said|in talks|reportedly|rumou?rs?|considering)\b"
          r"|\bmay (buy|acquire|sell|merge|cut|recall)\b")

NUMBER = r"(\d[\d,]*(?:\.\d+)?)"
CRORE = rf"{NUMBER}\s*crore"
TABLE_CRORE = rf"\(crore\)(?:\s+(?:Q[1-4]|FY\d+))*\s+{NUMBER}"
UNITS = rf"{NUMBER}\s+(?:units|scooters|cars|vehicles|bikes|packs|devices)"
PEOPLE = rf"{NUMBER}\s+(?:employees|people|workers|staff|jobs|karmachari\w*)"


def company_text(article, company, found):
    """The part of the article that talks about this company."""
    sentences = safe_sentences(article["body"])
    if len(found) == 1:
        return " ".join([clean_text(article["headline"])] + sentences)
    # Several companies: skip the shared headline, keep only this one's sentences
    names = [company["name"]] + company["aliases"]
    return " ".join(s for s in sentences if any(has_word(n, s, True) for n in names))


def find_event_type(text):
    for event_type, pattern in EVENT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return event_type
    return "other"


def find_status(text):
    if re.search(DENIED, text, re.IGNORECASE):
        return "denied"
    if re.search(RUMOUR, text, re.IGNORECASE):
        return "rumour"
    return "confirmed"


def find_value(text, event_type):
    """The main number: units, people or crore. None if there isn't one."""
    if event_type == "recall":
        patterns = [UNITS]
    elif event_type == "layoffs":
        patterns = [PEOPLE]
    else:
        patterns = [CRORE, TABLE_CRORE]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            number = float(match.group(1).replace(",", ""))
            return int(number) if number.is_integer() else number
    return None


GOOD = (r"\b(record|rose|rises|grew|growth|wins?|won|bags|bagged|boost|approval|approved|strong|healthy|profit up"
        r"|supply deal|badha|badhi|mazboot)\b")
BAD = (r"\b(fell|falls?|lost|loss|recall(s|ed)?|probe|penalty|lawsuit|fire|lay(s|ing)? ?offs?|laid off|blow|setback"
              r"|stopped|overheating|blaze|let(s|ting)? go of|retrench\w*|naukri se nikal\w*|weak|gira|giri|gir (gaya|gayi)|kamzor|ghata)\b")


def find_sentiment(article, company, found, status):
    """Good or bad for this company, with a sentence copied from the body."""
    sentences = safe_sentences(article["body"])
    if len(found) > 1:
        names = [company["name"]] + company["aliases"]
        sentences = [s for s in sentences if any(has_word(n, s, True) for n in names)]
    first = sentences[0] if sentences else ""
    if status == "denied":  # a denial alone is neither good nor bad
        return "neutral", first

    good = [s for s in sentences if re.search(GOOD, s, re.IGNORECASE)]
    bad = [s for s in sentences if re.search(BAD, s, re.IGNORECASE)]
    if good and bad:
        both = [s for s in good if s in bad]
        return "mixed", (both or bad)[0]
    if good:
        return "positive", good[0]
    if bad:
        return "negative", bad[0]
    return "neutral", first


def analyse(article, companies):
    """One result for every company in the article."""
    found = find_companies(article, companies)
    results = []
    for company in companies:
        if company["ticker"] not in found:
            continue
        text = company_text(article, company, found)
        event_type = find_event_type(text)
        status = find_status(text)
        sentiment, quote = find_sentiment(article, company, found, status)
        results.append({
            "ticker": company["ticker"],
            "event_type": event_type,
            "status": status,
            "value": find_value(text, event_type),
            "sentiment": sentiment,
            "quote": quote,
        })
    return results


if __name__ == "__main__":
    companies = get_companies()
    for article in get_published_articles():
        for r in analyse(article, companies):
            print(article["id"], r["ticker"], r["sentiment"], "|", r["quote"])