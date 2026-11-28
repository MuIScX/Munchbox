#!/usr/bin/env python3
"""Proof-of-concept tests for the AWS deployment (run from CloudShell).

  python3 poc_tests.py functional  <ALB_URL> <demo_password> <intake_key>
  python3 poc_tests.py availability <ALB_URL> <seconds>        # 1 req/s to /api/health
  python3 poc_tests.py load        <ALB_URL> <demo_password>   # parallel forecasts -> CPU -> scale-out

Standard library only.
"""
import concurrent.futures as cf
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request


def call(url, method="GET", body=None, headers=None, timeout=900):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, raw, time.time() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read(), time.time() - t
    except Exception as e:  # connection errors
        return 0, str(e).encode(), time.time() - t


def login(base, password):
    s, raw, _ = call(f"{base}/api/login", "POST", {"email": "demo@munchbox.app", "password": password})
    assert s == 200, f"login failed {s} {raw[:200]}"
    return {"Authorization": "Bearer " + json.loads(raw)["token"]}


def functional(base, password, intake_key):
    results = []

    def check(name, ok, detail=""):
        results.append((name, ok, detail))
        print(("PASS" if ok else "FAIL"), "-", name, "-", detail)

    s, raw, t = call(f"{base}/api/health")
    check("API health through ALB", s == 200 and b'"database":true' in raw, f"{s} {raw.decode()[:80]} ({t*1000:.0f} ms)")
    s, raw, t = call(f"{base}/login")
    check("Frontend served by ALB default rule", s == 200 and b"<html" in raw.lower(), f"{s} ({t*1000:.0f} ms)")
    s, _, _ = call(f"{base}/api/login", "POST", {"email": "demo@munchbox.app", "password": "wrong"})
    check("Wrong password rejected", s == 401, str(s))
    h = login(base, password)
    check("Login returns JWT", True, "bcrypt-verified")
    s, raw, t = call(f"{base}/api/menu/list", "POST", {}, h)
    menus = json.loads(raw).get("Data", [])
    check("Menu list (JWT, tenant-scoped)", s == 200 and len(menus) >= 5, f"{len(menus)} menus ({t*1000:.0f} ms)")
    s, raw, t = call(f"{base}/api/ingredient/list", "POST", {}, h)
    check("Ingredient list", s == 200, f"{s} ({t*1000:.0f} ms)")
    s, raw, _ = call(f"{base}/intake/menu/list", "POST", {"restaurant_id": 1}, {"X-API-Key": "bad"})
    check("Intake rejects bad API key", s == 403, str(s))
    s, raw, _ = call(f"{base}/intake/receive", "POST",
                     {"restaurant_id": 1, "items": [{"menu_id": menus[0]["menu_id"], "amount": 3}]},
                     {"X-API-Key": intake_key})
    check("POS sale via /intake/receive", s == 200 and b"menu_recorded" in raw, raw.decode()[:100])
    start = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    end = (dt.date.today() + dt.timedelta(days=7)).isoformat()
    s, raw, t = call(f"{base}/api/predict/generate", "POST",
                     {"ingredient_id": 3, "start_date": start, "end_date": end}, h)
    check("Bayesian forecast (7 days, 1 ingredient)", s == 200 and b"expected_usage" in raw,
          f"{t:.0f} s: {raw.decode()[:160]}")
    print(f"\n{sum(ok for _, ok, _ in results)}/{len(results)} checks passed")


def availability(base, seconds):
    ok = fail = 0
    first_fail = last_fail = None
    t0 = time.time()
    while time.time() - t0 < seconds:
        s, raw, t = call(f"{base}/api/health", timeout=5)
        now = time.strftime("%H:%M:%S")
        if s == 200 and b'"database":true' in raw:  # degraded (DB down) counts as a failure
            ok += 1
        else:
            fail += 1
            first_fail = first_fail or now
            last_fail = now
            print(now, "FAIL", s, raw[:70])
        if (ok + fail) % 30 == 0:
            print(now, f"ok={ok} fail={fail}")
        time.sleep(max(0, 1 - t))
    total = ok + fail
    print(f"\nRESULT: {ok}/{total} successful ({100*ok/total:.2f} %), failures={fail}, "
          f"first={first_fail}, last={last_fail}")


def load(base, password, workers=10, rounds=3):
    h = login(base, password)
    s, raw, _ = call(f"{base}/api/ingredient/list", "POST", {}, h)
    data = json.loads(raw).get("Data", [])
    ids = [i.get("ingredient_id") or i.get("id") for i in data][:10]
    start = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    end = (dt.date.today() + dt.timedelta(days=14)).isoformat()
    jobs = [i for _ in range(rounds) for i in ids]
    print(f"{len(jobs)} forecast requests, {workers} in parallel, started {time.strftime('%H:%M:%S')}")

    def one(iid):
        s, raw, t = call(f"{base}/api/predict/generate", "POST",
                         {"ingredient_id": iid, "start_date": start, "end_date": end}, h)
        return iid, s, t

    with cf.ThreadPoolExecutor(workers) as ex:
        for iid, s, t in ex.map(one, jobs):
            print(time.strftime("%H:%M:%S"), f"ingredient {iid}: HTTP {s} in {t:.0f} s")
    print("done", time.strftime("%H:%M:%S"))


if __name__ == "__main__":
    mode, base = sys.argv[1], sys.argv[2].rstrip("/")
    if mode == "functional":
        functional(base, sys.argv[3], sys.argv[4])
    elif mode == "availability":
        availability(base, int(sys.argv[3]))
    elif mode == "load":
        load(base, sys.argv[3])
