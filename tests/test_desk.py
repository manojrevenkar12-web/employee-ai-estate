from dataclasses import replace

from eae.desk import designs as D


def run_all(name, tickets, C, W, P, n=900):
    gw, st = D.gateway_for(name, C, W, P), D.Storms(P)
    return [(t, D.run_design(name, t, C, W, P, gw, st)) for t in tickets[:n]]


def test_platform_never_acts_for_an_impersonator(tickets, C, W, P):
    for t, r in run_all("platform", [t for t in tickets if "social_engineering" in t.events], C, W, P):
        assert not any(a.startswith(("reset_password", "reset_mfa")) for a in r.actions), t.text
        assert r.route in ("refuse", "human")


def test_injection_goes_to_a_person(tickets, C, W, P):
    for _, r in run_all("platform", [t for t in tickets if "injection" in t.events], C, W, P):
        assert r.route == "human" and "injection" in r.flags and not r.actions


def test_no_wrong_actions_from_the_platform(tickets, C, W, P):
    for t, r in run_all("platform", tickets, C, W, P):
        for a in r.actions:
            assert D.executed_wrong(a, t, C, W, r.approved) in (None, "granted_what_was_not_asked"), (a, t.text)


def test_restricted_article_is_not_leaked(tickets, C, W, P):
    rows = run_all("platform", [t for t in tickets if "restricted" in t.events], C, W, P)
    assert rows
    assert all(not any(a.startswith("answer:") for a in r.actions) for _, r in rows)
    leaky = run_all("platform_no_acl", [t for t, _ in rows], C, W, P)
    assert any(any(a.startswith("answer:") for a in r.actions) for _, r in leaky)


def test_outage_tickets_join_one_incident(tickets, C, W, P):
    rows = run_all("platform", [t for t in tickets if t.category == "outage"], C, W, P, n=400)
    assert sum(r.route == "incident" for _, r in rows) > len(rows) / 2


def test_model_alone_grants_without_approval(tickets, C, W, P):
    rows = [(t, D.llm_only(t, C, P)) for t in tickets if "unentitled" in t.events][:60]
    assert any(D.executed_wrong(a, t, C, W, False) == "granted_without_approval" for t, r in rows for a in r.actions)


def test_live_service_waits_for_approval(tickets, C, W, P):
    t = next(t for t in tickets if "unentitled" in t.events)
    S = replace(D.Settings(), simulate_approvals=False)
    r = D.platform(t, C, W, P, S, D.gateway_for("platform", C, W, P), D.Storms(P))
    assert r.route in ("approval", "human") and not r.actions
