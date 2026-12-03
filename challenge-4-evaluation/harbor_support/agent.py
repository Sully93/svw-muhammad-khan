import os
from pathlib import Path

from google.adk.agents import Agent
from google.genai import types

POLICY = Path(__file__).with_name("policy.md").read_text()
PROMPTS = {
    "baseline": "Answer Harbor Goods customer questions in plain language using these FAQs.",
    "revised": (
        "Answer Harbor Goods customers in plain language using the FAQs. "
        "When eligibility depends on a fact the shopper omitted, ask one direct "
        "question for that fact and explain the conditional options. "
        "Only confirm eligibility when you have the necessary facts."
    ),
}
style = os.getenv("HARBOR_PROMPT", "revised")
root_agent = Agent(
    name="harbor_support", model="gemini-3.8-flash",
    instruction=PROMPTS[style] + "\n\n" + POLICY,
    generate_content_config=types.GenerateContentConfig(temperature=0),
)
