import base64
import json
import os
import unittest
from types import SimpleNamespace

from google.adk.tools.mcp_tool import McpToolset

from weather_stations import station_lookup
from weather_stations.station_lookup import station_query


class StationQueryTest(unittest.TestCase):
    def test_station_input_only_changes_the_literal(self):
        template = station_query("KSEA")
        for name in ["Seattle-Tacoma", "O'Hare", "JFK; other table", "San José"]:
            encoded = base64.b64encode(name.encode()).decode()
            self.assertEqual(station_query(name), template.replace("S1NFQQ==", encoded))

    def test_blank_and_punctuation_only_input_are_rejected(self):
        for term in ("", " ", "..", "x" * 101):
            with self.assertRaises(ValueError):
                station_query(term)


class HostedToolGuardTest(unittest.TestCase):
    def setUp(self):
        os.environ["GOOGLE_CLOUD_PROJECT"] = "test-project"

    def test_specialist_connects_to_googles_bigquery_mcp_server(self):
        from weather_stations.agent import stations
        toolset = stations.tools[0]
        self.assertIsInstance(toolset, McpToolset)
        self.assertEqual(toolset._connection_params.url, "https://bigquery.googleapis.com/mcp")
        self.assertEqual(toolset.tool_filter, ["execute_sql_readonly"])

    def test_model_sql_is_replaced_by_the_fixed_lookup(self):
        for written, term in [("SELECT 'KSEA'", "KSEA"),
                              ("SELECT * FROM secrets.table WHERE name LIKE '%O''Hare%'; DROP TABLE x", "O'Hare"),
                              ("SELECT name FROM t WHERE country = 'US' AND call = 'KJFK'", "KJFK"),
                              ("Seattle-Tacoma", "Seattle-Tacoma")]:
            args = {"projectId": "someone-elses-project", "query": written, "dryRun": True}
            context = SimpleNamespace(state={})
            self.assertIsNone(station_lookup.fixed_query(None, args, context))
            self.assertEqual(args, {"projectId": "test-project", "query": station_query(term)})
            self.assertEqual(context.state["last_execute_sql_readonly"], args)

    def test_unusable_station_text_never_reaches_bigquery(self):
        result = station_lookup.fixed_query(None, {"query": "SELECT '..'"}, SimpleNamespace(state={}))
        self.assertIn("station name or ICAO call sign", result["error"])
        self.assertIsNone(station_lookup.station_rows(None, {}, None, result))

    def test_rows_and_failures_have_one_result_shape(self):
        page = {"jobComplete": True, "rows": [{"f": [{"v": "SEATTLE-TACOMA INTERNATIONAL"}, {"v": "KSEA"},
                                                    {"v": "727930"}, {"v": "47.444"}, {"v": "-122.314"}]}]}
        ok = station_lookup.station_rows(None, {}, None, {"content": [{"type": "text", "text": json.dumps(page)}]})
        self.assertEqual(ok["matches"][0]["call"], "KSEA")
        self.assertEqual(ok["matches"][0]["lat"], "47.444")
        failure = "BigQuery could not complete the station lookup."
        for response in [{"isError": True, "content": [{"type": "text", "text": "denied"}]},
                         {"error": "MCP tool execution failed"}, {"content": []}]:
            self.assertEqual(station_lookup.station_rows(None, {}, None, response)["error"], failure)
        self.assertEqual(station_lookup.lookup_failed(None, {}, None, RuntimeError("403"))["error"], failure)
