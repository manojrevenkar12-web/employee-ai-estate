from eae.governance import designs as G
from eae.seats import designs as S
from eae.world.adoption import make_seats


def test_licence_designs(W, C):
    seats = make_seats(W, C, "dev", 1)
    out = {d: S.run(d, W, C, seats, "dev", 1) for d in S.DESIGNS}
    assert out["platform"]["licence_usd_month"] < out["keep_all"]["licence_usd_month"]
    assert out["platform"]["wrongful_reclaims"] < out["idle_reclaim"]["wrongful_reclaims"] / 5
    assert out["platform"]["weekly_active_share"] >= out["idle_reclaim"]["weekly_active_share"]
    assert out["platform"]["measured_lift_lo"] <= out["platform"]["measured_lift"] <= out["platform"]["measured_lift_hi"]


def test_threat_model_uses_scanned_scopes(W):
    subs = G.make_submissions(W, "dev", 1)
    under = [s for s in subs if s.risky and s.declared != s.actual]
    assert under, "some builders under-declare"
    assert all(G.tier(s.actual) == "high" for s in under)
    out = {d: G.run(d, subs, W, "dev", 1) for d in G.DESIGNS}
    assert out["platform"]["risky_reached_company"] <= 2 < out["open_publish"]["risky_reached_company"]
    assert out["platform"]["reviewer_hours"] < out["security_review"]["reviewer_hours"] / 3
