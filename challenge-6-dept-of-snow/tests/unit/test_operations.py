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


def test_policy_id_inside_a_question_selects_that_procedure():
    passages = search_policy("What approval does OPS-01 require?")["passages"]
    assert [p["source"] for p in passages] == ["OPS-01"]
    # A road segment ID is not a procedure ID and must not empty the result.
    assert search_policy("road closure and reopening for NORTH-1")["passages"][0]["source"] == "ROAD-02"


def test_agent_search_results_supply_source_ids_and_indexed_text(monkeypatch):
    from app import policy

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [
                {"document": {"derivedStructData": {"link": "gs://bucket/policies/ROAD-02.txt",
                                                    "snippets": [{"snippet": "Only the <b>duty supervisor</b>"}]}}},
                {"document": {"derivedStructData": {"link": "gs://bucket/policies/OPS-01.txt", "snippets": []}}},
            ]}

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def post(self, url, **kwargs):
            assert url.endswith("dataStores/ads-procedures/servingConfigs/default_search:search")
            assert kwargs["json"]["query"] == "who confirms reopening"
            return Response()

    monkeypatch.setenv("ADS_POLICY_DATASTORE", "projects/p/locations/global/collections/default_collection/dataStores/ads-procedures")
    monkeypatch.setattr(policy.google.auth, "default", lambda scopes=None: (object(), "p"))
    monkeypatch.setattr(policy, "AuthorizedSession", lambda credentials: Session())
    monkeypatch.setattr(policy, "read_object", lambda link: "Dispatch text" if "OPS-01" in link else None)
    assert policy.search_policy("who confirms reopening") == {"passages": [
        {"source": "ROAD-02", "text": "Only the  duty supervisor"},
        {"source": "OPS-01", "text": "Dispatch text"}]}


def test_unreachable_procedure_store_is_reported_as_a_failure(monkeypatch):
    from app import policy

    def refuse(scopes=None):
        raise RuntimeError("no credentials")

    monkeypatch.setenv("ADS_POLICY_DATASTORE", "projects/p/locations/global/collections/default_collection/dataStores/ads-procedures")
    monkeypatch.setattr(policy.google.auth, "default", refuse)
    result = policy.search_policy("OPS-01")
    assert result["passages"] == [] and result["available"] is False


def test_backend_outage_is_distinct_from_an_unknown_id(monkeypatch):
    from app import ads_mcp

    def outage():
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(ads_mcp, "read_log", outage)
    for result in (ads_mcp.road_status("NORTH-1"), ads_mcp.public_road_status("NORTH-1"), ads_mcp.unit_status("PLOW-09")):
        assert result["available"] is False and result["found"] is None and "backend failure" in result["error"]
    assert ads_mcp.available_units()["available"] is False


def test_operator_can_list_available_plows(monkeypatch):
    import json
    from pathlib import Path

    from app import ads_mcp

    log = json.loads(Path(__file__).parents[2].joinpath("backend/operations.json").read_text())
    monkeypatch.setattr(ads_mcp, "read_log", lambda: log)
    units = ads_mcp.available_units()
    assert units["as_of"] == log["as_of"]
    assert [unit["id"] for unit in units["items"]] == ["PLOW-09"]
