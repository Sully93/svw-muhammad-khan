import os
from pathlib import Path

from google.adk.agents import Agent
from google.genai import types

POLICY = Path(__file__).with_name("policy.md").read_text()
PROMPTS = {
    "baseline": "Answer Harbor Goods customer questions in plain language using these FAQs.",
    "revised": (
        "Answer only what the customer asked, in plain language using the FAQs. "
        "For expedited-shipping questions, say which requested price or delivery "
        "time is undocumented. If shipping is the only question, stop there. "
        "For defect eligibility, use a delivery date or elapsed time already given. "
        "Through day 14 the replacement itself is free, including for final-sale items. "
        "State that entitlement without qualifying its cost or volunteering shipping details. "
        "If timing is missing and changes the eligibility answer, ask when delivery "
        "occurred and explain the conditional options. After day 14, only the "
        "documented free-replacement window has expired. Other remedies are unspecified. "
        "Never infer promises or prohibitions from policy silence."
    ),
}
style = os.getenv("HARBOR_PROMPT", "revised")
root_agent = Agent(
    name="harbor_support", model=os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash"),
    instruction=PROMPTS[style] + "\n\n" + POLICY,
    generate_content_config=types.GenerateContentConfig(temperature=0),
)
