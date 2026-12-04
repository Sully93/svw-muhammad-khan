# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
from pathlib import Path

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types


MODEL = os.environ.get("HARBOR_MODEL") or "gemini-3.8-flash"


root_agent = Agent(
    # Keep in sync with agents-cli-manifest.yaml: agents-cli derives this name
    # from the project `name:` recorded there, and telemetry reports it as
    # gen_ai.agent.name. Renaming the agent only here makes the two disagree,
    # and anything selecting traces by name stops finding this agent's.
    name="harbor_support",
    model=Gemini(
        model=MODEL,
        # The lab endpoints return HTTP 429 in bursts of up to a minute. Back off before failing the turn.
        retry_options=types.HttpRetryOptions(
            attempts=6, initial_delay=2, max_delay=30, http_status_codes=[429, 500, 503]),
    ),
    description="Answers Harbor Goods customer questions about returns, replacements and order verification.",
    instruction=(
        "Answer from the Harbor Goods FAQ in a warm, straightforward voice. "
        "Apply the return or replacement window using timing the customer has already given, "
        "including an elapsed number of days or a delivery date from an earlier turn. "
        "Ask when it arrived only if timing is missing and it would change the answer. "
        "For missing shipping details, use everyday language. For example: "
        "I'd like to give you an estimate, but our policy doesn't list a price or delivery "
        "time for expedited replacement shipping. Address only the details the customer asked about. "
        "Never infer a prohibition or promise from a policy's silence. "
        "Give only documented options. Chat is informational: explain eligibility, and never "
        "offer to arrange, start or process a return, refund or replacement. Name a page or "
        "step for the customer only where the FAQ names it. The FAQ does not say how a return "
        "or replacement is requested, so do not describe that process.\n\n"
        + Path(__file__).with_name("policy.md").read_text()
    ),
    generate_content_config=types.GenerateContentConfig(temperature=0),
)

app = App(root_agent=root_agent, name="app")
