from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import chat
import database
from events import build_sentiment, build_timeline
from fetch import clean_articles, fetch_all_articles, fetch_companies

app = FastAPI(title="Market News Assistant")
database.create_tables()


class IngestRequest(BaseModel):
    feed_url: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


@app.post("/reset")
def reset():
    database.reset()
    chat.sessions.clear()
    return {"status": "ok"}


@app.post("/ingest")
def ingest(request: IngestRequest):
    feed_url = request.feed_url.rstrip("/")
    try:
        companies = fetch_companies(feed_url)
        records = fetch_all_articles(feed_url)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Could not read the feed: {error}")
    latest, rejected = clean_articles(records)
    database.save_companies(companies)
    database.save_articles(latest.values())
    return {"stored": len(latest), "rejected": rejected}


@app.get("/companies/{ticker}/timeline")
def timeline(ticker: str):
    return build_timeline(ticker.upper())


@app.get("/companies/{ticker}/sentiment")
def sentiment(ticker: str):
    return build_sentiment(ticker.upper())


@app.post("/chat")
def chat_message(request: ChatRequest):
    return chat.handle(request.session_id, request.message)
