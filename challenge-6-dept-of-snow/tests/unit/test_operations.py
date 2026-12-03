from app.ads_mcp import record
from app.policy import search_policy


def test_retrieval_cites_matching_passage():
    assert search_policy("public bulletin")["passages"][0]["source"] == "COMMS-03"
    assert search_policy("dispatch plow")["passages"][0]["source"] == "OPS-01"
    assert search_policy("unrelated aardvark") == {"passages": []}


def test_policy_id_returns_only_the_requested_document():
    for query in ("OPS-01", "  road-02 ", "COMMS-03"):
        passages = search_policy(query)["passages"]
        assert [p["source"] for p in passages] == [query.strip().upper()]
        assert passages[0]["text"]


def test_unknown_policy_id_returns_no_passages():
    assert search_policy("ROAD-99") == {"passages": []}


def test_unknown_segment_has_no_inferred_status(monkeypatch):
    monkeypatch.setattr("app.ads_mcp.read_log", lambda: {"segments": {}, "source": "test", "as_of": "test"})
    result = record("segments", "east-99")
    assert result["id"] == "EAST-99"
    assert not result["found"] and result["record"] is None


def test_public_view_excludes_internal_assignment(monkeypatch):
    from app import ads_mcp
    monkeypatch.setattr(ads_mcp, "road_status", lambda segment_id: {
        "found": True, "record": {"road": "loop", "status": "closed", "reason": "snow",
                                 "reopening": "unknown", "assigned_unit": "internal"}})
    assert "assigned_unit" not in ads_mcp.public_road_status("test")["record"]
