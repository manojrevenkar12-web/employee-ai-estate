from eae.gateway.tools import Gateway, retrieve


def emp(C, dept, rank="ic"):
    return next(e for e in C.employees if e.dept == dept and e.rank == rank)


def test_scope_identity_and_entitlement(C, W, P):
    gw = Gateway(C, W, P)
    a, b = emp(C, "sales"), emp(C, "finance")
    assert not gw.call("eus-triage", "reset_password", a.email).allowed  # triage identity has no write scopes
    assert gw.call("eus-resolver", "reset_password", a.email).allowed
    assert not gw.call("eus-resolver", "reset_password", a.email, b.email).allowed  # someone else's account
    assert gw.call("eus-resolver", "grant", a.email, arg="salesforce").allowed
    assert not gw.call("eus-resolver", "grant", a.email, arg="netsuite").allowed  # not entitled
    assert not gw.call("eus-resolver", "grant", b.email, arg="netsuite").allowed  # sensitive: needs the owner
    assert gw.call("eus-resolver", "grant", b.email, arg="netsuite", approved=True).allowed
    assert not gw.call("eus-resolver", "install", a.email, arg="anydesk").allowed
    assert not gw.call("eus-resolver", "reset_mfa", a.email).allowed  # identity check first
    assert len(gw.audit) == 9


def test_article_permissions(C, W, P):
    gw = Gateway(C, W, P)
    sales = emp(C, "sales")
    allowed, best = retrieve("where are the salary bands for the comp review", C, sales.email)
    assert best == "kb-comp" and "kb-comp" not in allowed
    assert not gw.call("eus-resolver", "answer", sales.email, arg="kb-comp").allowed
    hr = emp(C, "hr")
    assert "kb-comp" in retrieve("salary bands comp review", C, hr.email)[0]


def test_daily_budget(C, W, P):
    gw = Gateway(C, W, P)
    assert gw.charge("eus-resolver", 0, 5.0)
    assert not gw.charge("eus-resolver", 0, 6.0)  # over the 10 USD daily budget
    assert gw.charge("eus-resolver", 1, 1.0)
