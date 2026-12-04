import os
import unittest
from types import SimpleNamespace

from google.adk.models.llm_response import LlmResponse
from google.genai import types

os.environ.setdefault(
    "DISCOVERY_ENGINE_DATASTORE_FULL_NAME",
    "projects/test/locations/global/collections/default_collection/dataStores/test",
)
from nightjar.agent import attach_sources


class SourceTests(unittest.TestCase):
    def test_private_answer_requires_a_private_reference(self):
        answer = LlmResponse(content=types.Content(role="model", parts=[types.Part(text="Unsupported statement.")]))
        result = attach_sources(SimpleNamespace(agent_name="private_desk"), answer)
        self.assertEqual(result.content.parts[0].text, "No supporting source was returned for this question.")

    def test_private_citation_omits_bucket_address(self):
        answer = LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text="Three tools.")]),
            grounding_metadata=types.GroundingMetadata(grounding_chunks=[
                types.GroundingChunk(retrieved_context=types.GroundingChunkRetrievedContext(
                    uri="gs://example-private-bucket/nightjar/nightjar-06.txt"))
            ]),
        )
        result = attach_sources(SimpleNamespace(agent_name="private_desk"), answer)
        self.assertIn("nightjar-06.txt", result.content.parts[0].text)
        self.assertNotIn("gs://", result.content.parts[0].text)

    def test_rendered_web_links_come_from_current_grounding(self):
        from nightjar.agent import bound_public_links, clear_public_sources
        context = SimpleNamespace(state={"public_sources": ["[Official listing](https://example.org/current)"]})
        answer = LlmResponse(content=types.Content(role="model", parts=[
            types.Part(text="See [the guide](https://example.org/invented).")]))
        result = bound_public_links(context, answer).content.parts[0].text
        self.assertIn("https://example.org/current", result)
        self.assertNotIn("https://example.org/invented", result)
        clear_public_sources(context)
        self.assertEqual(context.state["public_sources"], [])


def web(title, uri):
    return types.GroundingChunk(web=types.GroundingChunkWeb(title=title, domain=title, uri=uri))


class PublicSourceTests(unittest.TestCase):
    def ask(self, chunks):
        context = SimpleNamespace(agent_name="public_programs", state={})
        answer = LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text="Rain is likely.")]),
            grounding_metadata=types.GroundingMetadata(grounding_chunks=chunks))
        return attach_sources(context, answer).content.parts[0].text, context.state["public_sources"]

    def test_general_web_answers_keep_their_grounding_sources(self):
        text, sources = self.ask([web("weather.gov", "https://example.org/nws")])
        self.assertIn("Rain is likely.", text)
        self.assertEqual(sources, ["[weather.gov](https://example.org/nws)"])

    def test_oregon_agencies_lead_and_repeated_publishers_are_numbered(self):
        _, sources = self.ask([web("epa.gov", "https://example.org/epa"),
                               web("oregon.gov", "https://example.org/deq-1"),
                               web("oregon.gov", "https://example.org/deq-2"),
                               web("oregon.gov", "https://example.org/deq-1")])
        self.assertEqual(sources, ["[oregon.gov (1)](https://example.org/deq-1)",
                                   "[oregon.gov (2)](https://example.org/deq-2)",
                                   "[epa.gov](https://example.org/epa)"])

    def test_ungrounded_public_answer_is_withheld(self):
        text, sources = self.ask([])
        self.assertEqual(text, "No supporting source was returned for this question.")
        self.assertEqual(sources, [])

    def test_spaces_in_a_grounding_url_do_not_break_the_link(self):
        _, sources = self.ask([web("Weather for Portland, OR", "https://example.org/search?q=weather in Portland, OR")])
        self.assertEqual(sources, ["[Weather for Portland, OR](https://example.org/search?q=weather%20in%20Portland,%20OR)"])
