# Mission Ready Agents · Skills Validation Workshop

Workshop submission by Muhammad Khan. Each challenge includes its source, setup instructions and grading evidence.

| Challenge | Workshop points | What to inspect |
| --- | ---: | --- |
| [1 · Multi-agent workflow](challenge-1-workflows/) | 15 | An LLM root router sends each message down one path of a graph: research, fact checking and drafting for a new notice, or human revision, approval or discard for a draft under review. The Playground evidence follows one conversation. |
| [2 · Private and public search](challenge-2-rag/) | 15 | Nightjar Repair Collective retrieves six original, Gemini-generated procedure cards from a private index. The public specialist answers live questions with Google Search and cites its grounding sources, Oregon agencies first. |
| [3 · External systems with MCP](challenge-3-mcp/) | 15 | The station specialist looks up NOAA records through an ADK `McpToolset` on Google's hosted BigQuery MCP server. The weather specialist uses a custom NWS MCP server for the coordinates. |
| [4 · Agent evaluation](challenge-4-evaluation/) | 15 | Harbor Goods tests two prompts on eight fixed customer questions for accuracy, safety and three rubrics. The baseline passes 7/8 and the revised prompt 8/8. |
| [5 · Enterprise deployment](challenge-5-deployment/) | 10 | Harbor Goods Support is packaged for Agent Runtime. Screenshots show the deployment, enabled Gemini Enterprise registration and customer conversations. |
| [6 · Alaska Department of Snow](challenge-6-dept-of-snow/) | 30 | The storm desk combines an ADS operations MCP server, Google's Maps MCP server, procedures retrieved from an Agent Search data store, and Google Search. The evidence includes a nine-case evaluation and the deployed agent's replies. |

The cloud resources run in a temporary Qwiklabs project. Screenshots and recorded results are included for review after the lab ends.
