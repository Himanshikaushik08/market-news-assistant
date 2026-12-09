# Notes

## Three decisions and what I rejected

**1. Rules instead of an LLM.**
Rejected: calling Gemini or OpenAI to read articles and messages.
Why: rules work without a key, cost nothing, give the same result every time and are easier to explain.
Trade-off: unfamiliar wording gets missed.

**2. SQLite instead of a database server.**
Rejected: PostgreSQL or MongoDB.
Why: it is built into Python, needs no setup and is enough for this amount of data.
Trade-off: not meant for many writers or several service instances.

**3. Work out events when asked, instead of storing them.**
Rejected: saving finished events during ingest.
Why: corrections, new versions, withdrawals and deletions are always reflected, with no old results to repair.
Trade-off: every request re-reads all articles, so it slows down as news grows.

## When a model is called

Never. The service has only one mode, rules, and needs no API key. An LLM mode was not built or tested.
A next step would be to call a model only when the rules are unsure, check its output in code,
and compare evaluation results with and without it.

## A case where an AI tool was wrong

I used an AI assistant to help write the code. Its first event rules labelled the news that
Sahyadri Tech lost a banking client as `regulatory`, because the shared headline mentioned another
company's approval. After the first fix it became `results`, because of the word "revenue".
Checking the output showed both mistakes; the final label is `other`.

## What breaks at 1 lakh articles

- **Chat and API speed:** every request analyses every article again. A one-company question took about
  0.7 s with 5,000 articles, which suggests roughly 13 s or more at 1 lakh. Fix: analyse once at ingest,
  store the results with a company index, and recalculate only the affected company.
- **Ingest time:** the practice feed gives 6 articles per page and allows 4 requests in 2 seconds,
  so 1 lakh articles would take over 2 hours, while `/ingest` waits to reply. Fix: run it in the
  background and fetch only what changed, if the feed supports that.
- **Memory:** all records are held in memory during ingest. Fix: save page by page.
- **Chat sessions:** kept in memory, never expired, and lost on restart.

## Cost and latency per message

- **Model cost:** zero, because no model is called.
- **Latency with the 22 practice articles:** about 4 ms for a timeline or sentiment question,
  8 ms for a comparison, under 1 ms for a refusal or clarification.
  Measured by calling the chat function directly, without network time, on a 2-core Linux machine.
  The times for 1,000 and 5,000 articles used repeated copies of the practice articles.

## Known limits

- Reversed meaning, such as "loss narrowed", is judged wrongly.
- A politely worded command inside an article can be treated as news.
- Vague messages such as "tell me something" are called out of scope.
- Evaluation scores are on cases that were also used to improve the rules.
