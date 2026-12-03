"""Read the current workshop operations log for each MCP request."""
import json
import os

from google.cloud import storage
from mcp.server.fastmcp import FastMCP

server = FastMCP("ADS exercise operations")


def read_log():
    bucket = os.environ["ADS_BUCKET"]
    blob = storage.Client().bucket(bucket).blob("operations.json")
    return json.loads(blob.download_as_bytes(timeout=15))


def record(group: str, identifier: str) -> dict:
    data = read_log()
    key = identifier.strip().upper()
    item = data[group].get(key)
    return {"id": key, "source": data["source"], "as_of": data["as_of"],
            "found": item is not None, "record": item}


@server.tool()
def road_status(segment_id: str) -> dict:
    """Read an exercise road segment by the segment ID supplied by the operator."""
    return record("segments", segment_id)


@server.tool()
def public_road_status(segment_id: str) -> dict:
    """Read public-facing segment fields for a draft bulletin."""
    result = road_status(segment_id)
    if result["found"]:
        result["record"] = {key: result["record"][key] for key in
                            ("road", "status", "reason", "reopening")}
    return result


@server.tool()
def unit_status(unit_id: str) -> dict:
    """Read an exercise plow by the unit ID supplied by the operator."""
    return record("units", unit_id)


if __name__ == "__main__":
    server.run()
