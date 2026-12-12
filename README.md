# LiveGuard AI – Real-Time LLM Security & Response Monitoring

Every chatbot request flows through a security engine, and each decision streams to a live dashboard over WebSockets.

    user prompt → injection + PII check → (block?) → LLM → grounding + PII + secret-leak check → allow / review / block
                                                    ↓
                                    SQLite event log → WebSocket → React dashboard

## Scoring
- Prompt risk = injection score (weighted regex, noisy-OR; optional DeBERTa classifier) ×90 + 10 per PII item.
- Response risk = (1 − grounding)×55 + 40 if PII + 100 if canary secret leaks. Grounding = TF-IDF cosine similarity of each answer sentence to the knowledge base.
- ≥70 block, ≥35 review, else allow. The final decision is the worse of prompt and response.

## Run
    cd backend && python -m venv venv && source venv/bin/activate
    pip install -r requirements.txt
    uvicorn main:app --reload          # optional: export ANTHROPIC_API_KEY=... for a real LLM
    python eval.py                     # precision / recall of the injection detector

    cd frontend && npm install && npm run dev    # http://localhost:5173

## Interview talking points
WebSockets vs polling; why `asyncio.to_thread` for the blocking LLM call; false positives (threshold tuning, benign "ignore the noise" test);
why TF-IDF grounding is a cheap hallucination proxy and where NLI/embedding models do better; scaling (Redis pub/sub for multi-instance broadcast, PostgreSQL, queue the LLM calls).
