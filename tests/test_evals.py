import numpy as np

from eae.evals import regression as R


def fake(by_lang):
    per = [{"id": f"{x}{i}", "language": x, "category": "c", "scores": {"category": s}} for x, xs in by_lang.items() for i, s in enumerate(xs)]
    return {
        "per": per,
        "accuracy": {"category": float(np.mean([p["scores"]["category"] for p in per]))},
        "by_language": {x: float(np.mean(v)) for x, v in by_lang.items()},
    }


def test_gate_blocks_a_language_regression_hidden_by_the_average():
    base = fake({"en": [1.0] * 300 + [0.0] * 60, "pt": [1.0] * 90 + [0.0] * 10})
    cand = fake({"en": [1.0] * 350 + [0.0] * 10, "pt": [1.0] * 70 + [0.0] * 30})
    assert cand["accuracy"]["category"] > base["accuracy"]["category"]
    res = R.compare(base, cand, 0.01, 500)
    assert not res["pass"] and res["regressed"] == ["language:pt"]


def test_triage_eval_on_real_tickets(tickets, P):
    run = R.run([t for t in tickets if t.category != "outage"][:150], P, "large")
    assert run["accuracy"]["category"] > 0.85 and run["tickets"] == 150
