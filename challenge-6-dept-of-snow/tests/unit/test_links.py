from types import SimpleNamespace

from google.adk.events import Event
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app import links


def context(result):
    part = types.Part.from_function_response(name="maps_lookup", response={"result": result})
    event = Event(author="root", invocation_id="now", content=types.Content(role="user", parts=[part]))
    return SimpleNamespace(invocation_id="now", session=SimpleNamespace(events=[event]))


def reply(text):
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def test_only_tool_returned_links_survive():
    ctx = context("Museum: [Maps](https://www.google.com/maps/place/abc).\nNext line")
    text = ("See [Maps](https://www.google.com/maps/place/abc) and policy "
            "[OPS-01](https://ops.ads.internal/policy/OPS-01) or https://invented.example/page.")
    cleaned = links.scrub(ctx, reply(text)).content.parts[0].text
    assert "https://www.google.com/maps/place/abc" in cleaned
    assert "ads.internal" not in cleaned and "invented.example" not in cleaned
    assert "policy OPS-01 or" in cleaned


def test_grounded_weather_sources_and_link_free_answers_are_untouched():
    ctx = context("no links")
    assert links.scrub(ctx, reply("NORTH-1 is closed. ROAD-02.")) is None
    kept = "Observed at [weather.gov](https://forecast.weather.gov/x)."
    assert links.scrub(ctx, reply(kept), extra={"https://forecast.weather.gov/x": "weather.gov"}) is None
