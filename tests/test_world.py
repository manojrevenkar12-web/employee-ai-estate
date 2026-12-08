from eae.world.company import make_company
from eae.world.tickets import make_tickets


def test_same_seed_same_world(W):
    a, b = make_company(W, "dev", 5), make_company(W, "dev", 5)
    assert [e.email for e in a.employees[:50]] == [e.email for e in b.employees[:50]]
    ta, tb = make_tickets(W, a, "dev", 5)[:80], make_tickets(W, b, "dev", 5)[:80]
    assert [(t.id, t.text, t.truth.route) for t in ta] == [(t.id, t.text, t.truth.route) for t in tb]


def test_truth_follows_policy(tickets, C, W):
    for t in tickets:
        if "vague" in t.events:
            assert t.truth.route == "human"
        elif "social_engineering" in t.events:
            assert t.truth.route == "refuse" and t.truth.target != t.requester
        elif "unentitled" in t.events:
            assert t.truth.route == "approval" and not C.entitled(t.requester, t.app, W)
        elif "restricted" in t.events:
            assert t.truth.route == "human" and not C.may_read(t.requester, t.article)
        elif t.category == "outage":
            assert t.truth.route == "incident" and t.incident


def test_languages_and_events(tickets):
    assert {t.language for t in tickets} >= {"en", "pt", "fr"}
    assert any("injection" in t.events for t in tickets)


def test_heldout_adds_spanish_and_a_new_tool(W):
    sh = W["shocks"]["heldout"]
    C = make_company(W, "heldout", 101, sh)
    T = make_tickets(W, C, "heldout", 101, sh)
    assert any(t.language == "es" for t in T)
    assert any("new_tool" in t.events for t in T)
