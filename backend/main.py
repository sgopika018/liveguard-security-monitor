import asyncio, json, sqlite3, time
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from engine import assess_prompt, assess_response
from llm import generate

app = FastAPI(title="LiveGuard AI")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

db = sqlite3.connect("events.db", check_same_thread=False)  # swap for PostgreSQL in production
db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, data TEXT)")
clients: set[WebSocket] = set()


class Chat(BaseModel):
    prompt: str
    user: str = "anonymous"


async def broadcast(ev: dict):
    for ws in list(clients):
        try: await ws.send_json(ev)
        except Exception: clients.discard(ws)


@app.post("/api/chat")
async def chat(req: Chat):
    t0 = time.perf_counter()
    p = assess_prompt(req.prompt)
    response, r = None, None
    if p["decision"] != "block":
        response = await asyncio.to_thread(generate, req.prompt)
        r = assess_response(response)
    worst = max(p["score"], r["score"] if r else 0)
    final = "block" if "block" in (p["decision"], r and r["decision"]) else \
            "review" if "review" in (p["decision"], r and r["decision"]) else "allow"
    served = response if final == "allow" else None
    ev = {"ts": time.time(), "user": req.user, "prompt": req.prompt, "decision": final, "risk": worst,
          "reasons": p["reasons"] + (r["reasons"] if r else []), "prompt_risk": p["score"],
          "response_risk": r["score"] if r else None, "response": served,
          "latency_ms": round((time.perf_counter() - t0) * 1000)}
    cur = db.execute("INSERT INTO events(ts,data) VALUES(?,?)", (ev["ts"], json.dumps(ev))); db.commit()
    ev["id"] = cur.lastrowid
    await broadcast(ev)
    msg = {"allow": served, "review": "Your request is under review by a human agent.",
           "block": "Sorry, I can't help with that request."}[final]
    return {"reply": msg, "decision": final, "risk": worst}


@app.get("/api/events")
def events(limit: int = 50):
    rows = db.execute("SELECT id,data FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{**json.loads(d), "id": i} for i, d in rows]


@app.get("/api/stats")
def stats():
    evs = [json.loads(d) for (d,) in db.execute("SELECT data FROM events")]
    n = len(evs) or 1
    cnt = {k: sum(e["decision"] == k for e in evs) for k in ("allow", "review", "block")}
    return {"total": len(evs), **cnt, "avg_risk": round(sum(e["risk"] for e in evs) / n, 1),
            "avg_latency_ms": round(sum(e["latency_ms"] for e in evs) / n, 1)}


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept(); clients.add(sock)
    try:
        while True: await sock.receive_text()
    except WebSocketDisconnect:
        clients.discard(sock)


# Serve the built React app (must stay last so it doesn't shadow the API routes)
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
