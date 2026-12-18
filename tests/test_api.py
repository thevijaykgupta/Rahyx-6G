"""RAHYX-6G backend API (backend/api.py): only wireless routes are registered; saved results load."""


def test_health(client):
    j = client.get("/api/health").json()
    assert j["project"] == "RAHYX-6G" and j["status"] == "ok"
    assert j["results_available"]["sim"] and j["results_available"]["phy"]


def test_only_wireless_routes_are_registered(api_module):
    paths = {r.path for r in api_module.app.routes}
    assert {"/api/health", "/api/sim/scenarios", "/api/sim/run", "/api/sim/results", "/api/phy/linkbudget",
            "/api/phy/pattern", "/api/phy/ris", "/api/phy/mobility", "/api/phy/results"} <= paths
    for steg in ("/api/embed", "/api/extract", "/api/analyze", "/api/attack", "/api/metrics", "/api/twin", "/api/routing"):
        assert steg not in paths


def test_sim_scenarios(client):
    j = client.get("/api/sim/scenarios").json()
    assert "malicious_relay" in j["scenarios"] and j["policies"] == ["A", "B", "C", "D", "D+"]


def test_sim_run_executes_and_is_reproducible(client):
    q = "/api/sim/run?scenario=malicious_relay&policy=D&seed=0&messages=4"
    a, b = client.get(q).json(), client.get(q).json()
    assert 0 <= a["kpi"]["delivery_rate"] <= 1 and len(a["messages"]) == 4
    assert a["kpi"] == b["kpi"]


def test_sim_run_rejects_bad_input(client):
    assert client.get("/api/sim/run?scenario=nope").status_code == 400
    assert client.get("/api/sim/run?policy=Z").status_code == 400
    assert client.get("/api/sim/run?messages=0").status_code == 400


def test_saved_results_load(client):
    r = client.get("/api/sim/results").json()
    assert "summary" in r and "config" in r
    p = client.get("/api/phy/results").json()
    assert "summary" in p and "slicing" in p


def test_phy_endpoints(client):
    lb = client.get("/api/phy/linkbudget").json()
    assert len(lb["points"]) == 60 and lb["max_range_m"] > 0
    assert len(client.get("/api/phy/pattern").json()["theta_deg"]) == 361
    assert len(client.get("/api/phy/ris").json()["rows"]) == 4
    assert client.get("/api/phy/mobility").json()["handover_stats"] is not None
    assert client.get("/api/phy/linkbudget?f_ghz=9999").status_code == 400
