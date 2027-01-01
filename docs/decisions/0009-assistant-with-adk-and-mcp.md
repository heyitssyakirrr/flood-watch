# 0009 — Build the assistant with Google ADK and an MCP server

- **Date:** 2027-01-01
- **Status:** Accepted
- **Phase:** 7 (decided in Phase 1)

## Context
Phase 7 planned an assistant with tool calling, but named no framework, and MCP was optional. Syakir is aiming for GenAI engineer roles, where agent frameworks such as Google ADK and MCP are asked for. Flood-watch suits an agent: a question can need the river level, the rain, the forecast or the alerts, and the agent must choose.

Time is limited (8-12 hours a week), so adding this means cutting something else.

## Options
**How the assistant is built**

| Option | Pros | Cons |
|---|---|---|
| Plain tool calling (our own loop) | Fewest packages, easy to understand | We write the loop, logging and evaluation ourselves; no framework to show |
| LangGraph | Good for fixed, controlled steps | Our questions need a free choice of tools, not fixed steps |
| **Google ADK** | Agent, tools and evaluation in one framework; asked for in job ads | Many packages; changes often |

**How the agent reaches the tools**

| Option | Pros | Cons |
|---|---|---|
| Call Python functions directly | Simplest and fastest | Only our own agent can use them |
| **MCP server** | Claude Desktop and other apps can use the same tools | One more part to run and test |

**When**

| Option | Pros | Cons |
|---|---|---|
| Small version after Phase 1 | ADK and MCP work to show in January | The model comes about a week later |
| **All in Phase 7** | Model and alerts are not delayed; the agent has a forecast to use | Nothing to show until about March |

## Decision
In Phase 7, build one **Google ADK agent** that uses our own **MCP server**. The MCP server has six read-only tools: `find_station`, `latest_reading`, `recent_rain`, `station_history`, `flood_forecast` and `active_alerts`. The dashboard chat box comes first, then Telegram questions.

To make room, we cut Power BI, the 30 and 120-minute model versions and the multi-page dashboard. Extra upstream rain stations are added in Phase 5, only if the first model misses floods or warns too late.

## Why
- **MCP is a choice, not a need.** One Python agent could call the functions directly. We use MCP so that other apps can use the same tools, and to learn it.
- **The agent only answers questions.** Collecting, cleaning, forecasting and deciding to send an alert stay as code and model. Writing an alert stays one LLM call plus the number check. A warning must not depend on an LLM choosing the right step.
- **Safety is in code, not only in the prompt.** Code adds the reading time and the disclaimer, and the number check blocks numbers that did not come from a tool. The agent never says a place is safe.
- **60 test questions, not 20.** With 18 of 20 right, the true rate could be about 70-97%. We use 20 questions to improve the agent and 40 only for the final result.

## Consequences
- Phase 6 must save each run's readings and forecasts, because the tools read them. The 3-hour collector files are too old for "now" questions.
- Even then, readings are about 7-90 minutes old, because JPS itself is late. Every answer states the age.
- **Packages (checked 1 Jan 2027, rules only, not installed):** ADK 2.17.1, MCP 2.4.1 and Streamlit 1.69.0 fit together on Python 3.12. ADK 2.17.1 does not fit with Streamlit 1.66.1 (`watchdog` versions). In MCP version 2, `FastMCP` is now called `MCPServer`. Check all of this again in Phase 7.
- **LLM:** DeepSeek first, then a Gemini Flash-Lite model on the same questions. ADK's source has an `OpenAILlm` class that accepts DeepSeek's address, but the ADK website does not document it for Python, so test it first. LiteLLM is the backup. Turn DeepSeek's thinking mode off, because it has extra rules when tools are used.
- The dashboard is public, so the chat box needs a daily question limit.
- Telegram questions and 15-minute scoring need an always-on host. That is chosen in Phase 6.
- Replaces the Power BI part of decision 0002.
