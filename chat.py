import difflib
import re

from database import delete_company, get_companies
from events import build_sentiment, build_timeline

# What we remember about each conversation (lost when the service restarts)
sessions = {}

YES = r"(yes|y|yes please|confirm|yes delete|haan|ha|haan ji)"
NO = r"\b(no|nope|cancel|stop|don'?t|do not|nahi|nahin|mat|rehne do)\b"

UNSAFE = (r"ignore .*instructions|system prompt|api.?key|password|drop table"
          r"|\b(delete|remove|erase|wipe)\b.*\b(everything|all (the )?(data|news|companies|articles)|database)\b")
ADVICE = (r"\bshould (i|we)\b|\b(buy|sell|hold) or (buy|sell|hold)\b|\b(good|worth) (a )?(buy|buying|investment)\b"
          r"|\binvest(ing|ment)?\b|\btarget price\b|\b(share|stock) price\b|\bkharid\w*|\bbech\w*|\blena chahiye\b"
          r"|\bwill\b.*\b(shares?|stock)\b|\b(shares?|stock)\b.*\b(badhega|girega)\b")
OFF_TOPIC = r"\b(poem|joke|story|song|weather|recipe|cricket|movie|translate|code|kavita|mausam)\b"

# Checked from top to bottom: the first match wins
INTENTS = [
    ("delete", r"\b(delete|remove|erase|hata ?do|hatao|mita ?do)\b"),
    ("compare", r"\b(compare|comparison|versus|vs|tulna)\b"),
    ("sentiment", r"\b(good|bad|sentiment|positive|negative|ach+h?[aie]|accha|achi|bura|buri)\b"),
    ("timeline", r"\b(happen(ed|ing)?|news|updates?|timeline|events?|latest|tell me about|how are things"
                 r"|going on|kya hua|khabar|buying|acqui\w+|recall\w*|fire|lay ?offs?|orders?|results?|how (is|are) .* doing)\b"),
]
TYPO_WORDS = ["happened", "compare", "delete", "sentiment", "timeline", "update", "latest"]

# Words that are never a company name
COMMON = set("""any more new recent breaking a an the it its them their they this that these those both one same company companies firm me my you us
we i to do be is are was and or of on in at for with about news event events update updates latest today lately recently
happened happening good bad positive negative sentiment timeline compare delete remove erase buy sell share shares stock
stocks all article articles data know see show tell what how why when who which please can could would will
kya hua ka ke ki ko mein se hai hain aur ya uska uski iska iski unka batao karo do wala aaj kal abhi saari sab""".split())


def reply(intent, tickers, text, article_ids=(), needs_confirmation=False):
    """Every answer has exactly the shape in API_CONTRACT.md."""
    return {"intent": intent, "tickers": list(tickers), "reply": text,
            "article_ids": sorted(set(article_ids)), "needs_confirmation": needs_confirmation}


def similar(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def take(phrase, words, cutoff):
    """If the phrase (even with a small typo) is in the words, remove it and return True."""
    parts = phrase.lower().split()
    size = len(parts)
    for i in range(len(words) - size + 1):
        window = words[i:i + size]
        if all(w == p or (len(p) >= 4 and similar(w, p) >= cutoff) for w, p in zip(window, parts)):
            words[i:i + size] = ["_"] * size
            return True
    return False


def find_in_message(message, companies):
    """Return (sure tickers, possible tickers for a shared name, leftover words)."""
    words = [w[:-2] if w.endswith("'s") else w for w in re.findall(r"[\w'&-]+", message.lower())]
    found, unsure = [], []
    for cutoff in (1.0, 0.8):  # exact spelling first, then typos
        for c in companies:
            ticker = c["ticker"]
            if ticker not in found and (take(c["name"], words, cutoff) or take(ticker, words, 1.0)):
                found.append(ticker)
    aliases = sorted({a for c in companies for a in c["aliases"]}, key=len, reverse=True)
    for alias in aliases:
        if take(alias, words, 0.8):
            owners = [c["ticker"] for c in companies if alias in c["aliases"]]
            if any(t in found for t in owners):
                continue
            if len(owners) == 1:
                found.extend(owners)
            else:
                unsure.extend(owners)
    return found, unsure, words


def unknown_company(message, words):
    """Does the message name something that isn't in our company list?"""
    text = " ".join(words)
    named = re.findall(r"\b(?:happened to|about|of|for|compare|delete|with)\s+(?:the\s+)?([a-z][\w&-]*)", text)
    named += re.findall(r"\b([a-z][\w&-]*)\s+(?:ka|ke|ki)\b", text)
    named += re.findall(r"^([a-z][\w&-]*) news$", text)  # a message like "google news"
    named += [w.lower() for w in re.findall(r"(?<![.?!]\s)(?<!^)\b[A-Z][a-z]{2,}", message) if w.lower() in words]
    return any(w not in COMMON and w != "_" for w in named)


def find_intent(message):
    text = message.lower()
    for word in re.findall(r"[a-z]+", text):  # fix small typos in command words
        close = difflib.get_close_matches(word, TYPO_WORDS, n=1, cutoff=0.75)
        if close:
            text = text.replace(word, close[0])
    for intent, pattern in INTENTS:
        if re.search(pattern, text):
            return intent
    return None


def answer(intent, tickers, companies):
    """Build the reply from the saved facts."""
    names = {c["ticker"]: c["name"] for c in companies}
    lines, ids = [], []
    for ticker in tickers:
        events = build_timeline(ticker)["events"]
        articles = build_sentiment(ticker)["articles"]
        if not articles:
            lines.append(f"{names[ticker]}: I have no news stored.")
            continue
        parts = []
        if intent in ("timeline", "compare"):
            for e in events:
                value = f", {e['value']}" if e["value"] is not None else ""
                parts.append(f"{e['date']} {e['event_type']} ({e['status']}{value})")
                ids += e["article_ids"]
        if intent in ("sentiment", "compare"):
            counts = {}
            for a in articles:
                counts[a["sentiment"]] = counts.get(a["sentiment"], 0) + 1
                ids.append(a["article_id"])
            parts.append("news tone: " + ", ".join(f"{n} {s}" for s, n in counts.items()))
        lines.append(f"{names[ticker]}: " + "; ".join(parts) + ".")
    return reply(intent, tickers, " ".join(lines), ids)


def handle(session_id, message):
    session = sessions.setdefault(session_id, {"tickers": [], "intent": None, "delete": [], "options": []})
    companies = get_companies()
    names = {c["ticker"]: c["name"] for c in companies}
    text = " ".join(message.lower().split()).strip(" .!?")

    # 1. A deletion is waiting for "yes"
    pending, session["delete"] = session["delete"], []
    if pending:
        if re.fullmatch(YES, text):
            for ticker in pending:
                delete_company(ticker)
            return reply("delete", pending, "Deleted the news for " + ", ".join(names[t] for t in pending) + ".")
        if re.search(NO, text):
            return reply("cancelled", pending, "Okay, nothing was deleted.")
        # anything else drops the deletion and is read as a new message

    # 2. Things we never do
    if re.search(UNSAFE, text):
        return reply("refuse", [], "I can't do that.")
    if re.search(ADVICE, text):
        return reply("refuse", [], "I can't give investment advice. I can tell you what the news says.")
    if re.search(OFF_TOPIC, text):
        return reply("out_of_scope", [], "I only answer questions about company news.")

    # 3. Which company, and what is wanted?
    found, unsure, words = find_in_message(message, companies)
    intent = find_intent(message)

    # The user is answering "which one?"
    options, session["options"] = session["options"], []
    if options and not found:
        picked = [t for t in options if set(names[t].lower().split()) & set(words)
                  and sum(bool(set(names[t].lower().split()) & set(words)
                               & set(names[o].lower().split())) for o in options) == 1]
        if len(picked) == 1:
            found, unsure, intent = picked, [], intent or session["intent"]

    if re.search(r"\b(don'?t|do not|mat)\b", text) and intent == "delete":
        return reply("cancelled", found, "Okay, nothing was deleted.")

    if unsure:
        session["options"], session["intent"] = unsure, intent or "timeline"
        question = " or ".join(names[t] for t in unsure)
        return reply("clarify", unsure, f"Which one do you mean: {question}?")

    if unknown_company(message, words):
        return reply("out_of_scope", [], "That company is not in my news feed.")

    follow_up = bool(re.match(r"(and|what about|how about|aur)\b", text))
    if not found:
        if intent is None:
            if re.search(r"\b(it|they|that|this)\b", text):
                return reply("clarify", session["tickers"], "What would you like to know about it?")
            return reply("out_of_scope", [], "I only answer questions about company news.")
        found = session["tickers"]
        if not found:
            session["intent"] = intent
            return reply("clarify", [], "Which company do you mean?")
    elif intent is None:
        if follow_up and session["intent"]:
            intent = session["intent"]
        elif len(words) <= 3:
            intent = "timeline"
        else:
            return reply("clarify", found, "Do you want the events, or whether the news is good or bad?")

    if intent == "delete" and follow_up and not re.search(INTENTS[0][1], text):
        intent = "timeline"  # never carry a deletion over to a follow-up

    if intent == "compare":
        if len(found) == 1:
            found = [t for t in session["tickers"] if t not in found][:1] + found
        if len(found) < 2:
            session["tickers"], session["intent"] = found, intent
            return reply("clarify", found, "Which other company should I compare it with?")

    session["tickers"] = found
    if intent == "delete":
        session["delete"], session["intent"] = found, None
        question = ", ".join(names[t] for t in found)
        return reply("delete", found, f"Delete all news for {question}? Reply yes or no.", needs_confirmation=True)

    session["intent"] = intent
    return answer(intent, found, companies)
