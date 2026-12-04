"""Read the current workshop operations log for each MCP request."""
import json
import os

from google.cloud import storage
from mcp.server.fastmcp import FastMCP

server = FastMCP("ADS exercise operations")
OUTAGE = "The operations log could not be read. This is a backend failure, not a missing ID."


def read_log():
    bucket = os.environ["ADS_BUCKET"]
    blob = storage.Client().bucket(bucket).blob("operations.json")
    return json.loads(blob.download_as_bytes(timeout=15))


def load():
    """Return the log, or None when the backend cannot supply it."""
    try:
        return read_log()
    except Exception:  # storage, credential, configuration or parsing failure
        return None


def record(group: str, identifier: str) -> dict:
    key = identifier.strip().upper()
    data = load()
    if data is None:
        return {"id": key, "available": False, "found": None, "record": None, "error": OUTAGE}
    item = data[group].get(key)
    return {"id": key, "available": True, "source": data["source"], "as_of": data["as_of"],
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


@server.tool()
def available_units() -> dict:
    """List every exercise plow whose logged status is available."""
    data = load()
    if data is None:
        return {"available": False, "items": None, "error": OUTAGE}
    return {"available": True, "source": data["source"], "as_of": data["as_of"],
            "items": [dict(unit, id=key) for key, unit in data["units"].items()
                      if unit.get("status") == "available"]}


if __name__ == "__main__":
    server.run()
