"""CI smoke test against the compose stack: Slack-signed events and portal tickets through the API on Postgres."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request

API = "http://localhost:8000"


def call(path: str, body: dict | bytes | None, headers: dict) -> tuple[int, dict]:
    data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(API + path, method="POST" if data is not None else "GET", data=data, headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def slack(payload: dict, secret: str = "dev-signing-secret") -> tuple[int, dict]:
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    sig = "v0=" + hmac.new(secret.encode(), b"v0:" + ts.encode() + b":" + body, hashlib.sha256).hexdigest()
    return call("/slack/events", body, {"x-slack-request-timestamp": ts, "x-slack-signature": sig})


def main() -> None:
    assert slack({"type": "url_verification", "challenge": "c1"}) == (200, {"challenge": "c1"})
    assert slack({"type": "url_verification", "challenge": "c1"}, secret="wrong")[0] == 401
    code, out = slack({"type": "event_callback", "event": {"type": "message", "user": "e00010", "text": "VPN won't connect from home", "client_msg_id": "ci-1"}})
    assert code == 200 and out["ticket"]["state"] == "resolved", out
    admin = {"x-api-key": "dev-admin"}
    sales = next(e for i in range(200) if (e := call(f"/v1/directory/e{i:05d}", None, admin)[1]).get("dept") == "sales" and e["rank"] == "ic")
    code, out = call(
        "/v1/tickets", {"ticket_id": "ci-2", "requester": sales["email"], "text": "Can I get access to netsuite? I need it for a project"}, {"x-api-key": "dev-intake"}
    )
    assert code == 201 and out["state"] == "waiting_for_approval" and not out["actions"], out
    code, out = call("/v1/approvals/ci-2", {"approve": True}, {"x-api-key": "dev-approver"})
    assert code == 200 and out["actions"] == ["grant:netsuite"], out
    print("slack events verified; a ticket waited for an approval, then ran through the gateway, on Postgres")


if __name__ == "__main__":
    main()
