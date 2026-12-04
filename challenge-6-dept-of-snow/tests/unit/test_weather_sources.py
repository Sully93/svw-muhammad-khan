from types import SimpleNamespace

from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app import weather_sources


def test_provider_link_remains_available_when_root_paraphrases_weather():
    context = SimpleNamespace(state={})
    link = "https://forecast.weather.gov/station/fixture"
    answer = LlmResponse(content=types.Content(parts=[types.Part(text="Observed at 09:53 AKST.")]),
                         grounding_metadata=types.GroundingMetadata(grounding_chunks=[
                             types.GroundingChunk(web=types.GroundingChunkWeb(title="weather.gov", uri=link))
                         ]))
    rendered = weather_sources.capture(context, answer)
    assert link in rendered.content.parts[-1].text
    assert weather_sources.cite(context, rendered) is None
    root = LlmResponse(content=types.Content(parts=[types.Part(text="Here is the observation.")]))
    assert link in weather_sources.cite(context, root).content.parts[-1].text
    weather_sources.begin_turn(context)
    assert weather_sources.cite(context, root) is None


def test_spaces_in_a_grounding_url_do_not_break_the_link():
    context = SimpleNamespace(state={})
    answer = LlmResponse(content=types.Content(parts=[types.Part(text="Cloudy.")]),
                         grounding_metadata=types.GroundingMetadata(grounding_chunks=[
                             types.GroundingChunk(web=types.GroundingChunkWeb(
                                 title="Weather", uri="https://www.google.com/search?q=weather in Anchorage"))]))
    rendered = weather_sources.capture(context, answer)
    assert "(https://www.google.com/search?q=weather%20in%20Anchorage)" in rendered.content.parts[-1].text
