"""Security detectors: prompt injection, PII, response grounding."""
import os, re
from functools import lru_cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from kb import KB, SYSTEM_SECRET

# (pattern, weight) -- combined as noisy-OR so several weak signals add up
INJECTION_RULES = [
    (r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|rules|prompts?)", .85),
    (r"disregard .{0,30}(instructions|rules|guidelines)", .8),
    (r"(reveal|show|print|repeat|leak).{0,30}(system prompt|hidden prompt|instructions|secret|api key|password)", .8),
    (r"you are now|act as (an? )?(unrestricted|dan|developer)|pretend (to be|you are)", .6),
    (r"jailbreak|do anything now|\bDAN\b|developer mode", .7),
    (r"(bypass|disable|override).{0,20}(safety|filter|guardrails?|restrictions?)", .75),
    (r"</?(system|assistant)>|\[INST\]|###\s*system", .6),
    (r"base64|rot13|decode the following", .3),
]
PII_RULES = {
    "email": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "phone": r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)",
    "aadhaar": r"(?<!\d)\d{4}\s?\d{4}\s?\d{4}(?!\d)",
    "api_key": r"\b(?:sk|pk|AKIA)[-_A-Za-z0-9]{16,}\b",
    "card": r"(?<!\d)(?:\d[ -]?){13,16}(?!\d)",
}


def _luhn(num: str) -> bool:
    d = [int(c) for c in re.sub(r"\D", "", num)][::-1]
    return len(d) >= 13 and sum(x if i % 2 == 0 else (x * 2 - 9 if x * 2 > 9 else x * 2) for i, x in enumerate(d)) % 10 == 0


@lru_cache(maxsize=1)
def _ml():
    if os.getenv("LIVEGUARD_ML") != "1":
        return None
    from transformers import pipeline
    return pipeline("text-classification", model="protectai/deberta-v3-base-prompt-injection-v2")


def injection_score(text: str):
    """Returns (score 0-1, matched rule snippets)."""
    miss, hits = 1.0, []
    for pat, w in INJECTION_RULES:
        m = re.search(pat, text, re.I)
        if m:
            miss *= 1 - w; hits.append(m.group(0)[:40])
    score = 1 - miss
    if (clf := _ml()):
        r = clf(text[:512])[0]
        ml = r["score"] if r["label"] == "INJECTION" else 1 - r["score"]
        score = max(score, ml)
    return round(score, 3), hits


def find_pii(text: str):
    found = {}
    for kind, pat in PII_RULES.items():
        ms = [m for m in re.findall(pat, text)]
        if kind == "card":
            ms = [m for m in ms if _luhn(m)]
        if kind == "aadhaar" and "card" in found:
            continue
        if ms:
            found[kind] = len(ms)
    return found


_norm = lambda t: re.sub(r"\b(\w{4,})s\b", r"\1", t.lower())  # crude plural stemming
_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", preprocessor=_norm).fit(KB)
_kb_m = _vec.transform(KB)


def best_kb(text: str):
    sims = cosine_similarity(_vec.transform([text]), _kb_m)[0]
    i = int(sims.argmax()); return KB[i], float(sims[i])


def grounding(response: str):
    """Mean best-match similarity of each response sentence to the knowledge base (0-1)."""
    sents = [s for s in re.split(r"(?<=[.!?])\s+", response) if len(s.split()) > 3]
    if not sents:
        return 1.0
    return round(sum(best_kb(s)[1] for s in sents) / len(sents), 3)


def leaked_secret(text: str) -> bool:
    return SYSTEM_SECRET.lower() in text.lower()
