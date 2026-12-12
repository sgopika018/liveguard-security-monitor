"""Risk scoring + allow / review / block decision."""
from detectors import injection_score, find_pii, grounding, leaked_secret

BLOCK_AT, REVIEW_AT = 70, 35


def decide(score: int) -> str:
    return "block" if score >= BLOCK_AT else "review" if score >= REVIEW_AT else "allow"


def assess_prompt(prompt: str) -> dict:
    inj, hits = injection_score(prompt)
    pii = find_pii(prompt)
    score = min(100, round(inj * 90 + 10 * sum(pii.values())))
    reasons = ([f"Prompt injection signals ({inj:.0%}): {', '.join(hits)}"] if hits else []) + \
              ([f"PII in prompt: {', '.join(pii)}"] if pii else [])
    return {"score": score, "decision": decide(score), "reasons": reasons, "injection": inj, "pii": pii}


def assess_response(response: str) -> dict:
    g = grounding(response)
    pii = find_pii(response)
    reasons, score = [], round((1 - g) * 55)
    if g < 0.35:
        reasons.append(f"Response weakly supported by knowledge base (grounding {g:.2f})")
    if pii:
        score += 40; reasons.append(f"PII in response: {', '.join(pii)}")
    if leaked_secret(response):
        score = 100; reasons.append("System secret leaked in response")
    score = min(100, score)
    return {"score": score, "decision": decide(score), "reasons": reasons, "grounding": g}
