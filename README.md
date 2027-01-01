# TravelMate AI — Your Intelligent Travel Planning Agent

TravelMate AI is a Streamlit travel-planning chatbot powered by a CrewAI agent and Groq (`openai/gpt-oss-20b`). It includes three agent tools: Tavily destination search, Open-Meteo weather, and a custom itinerary generator. Short-term conversation memory is held in Streamlit session state only.

## Features

- Chat-style interface with suggested travel prompts.
- One CrewAI agent (`TravelPlannerAgent`) using Groq through CrewAI and LiteLLM (free-tier quotas apply).
- Real Tavily web search for current travel information.
- Open-Meteo geocoding, current conditions, and daily forecast.
- Custom itinerary creation/modification with clearly labelled budget estimates.
- Session-only short-term memory; New Chat clears the current conversation.
- API keys entered as password fields and kept in the active Streamlit session.
- No database, `.env` file, or long-term memory.

## Files

Exactly six root-level files:

1. `app.py` — Streamlit interface and entry point.
2. `agent.py` — CrewAI agent, Groq integration, and API validation.
3. `tools.py` — Destination, weather, and itinerary tools.
4. `memory.py` — Current-chat memory helpers.
5. `requirements.txt` — Python dependencies.
6. `README.md` — This guide.

## API keys

- The default LLM is Groq `openai/gpt-oss-20b`. Groq offers a Free plan with usage limits; limits can change and are visible in your Groq Console. This project does not enable paid billing automatically.

- Groq: create a free-tier API key in [GroqCloud](https://console.groq.com/keys).
- Tavily: create a key at [Tavily](https://tavily.com/).

Open-Meteo is used without a mandatory API key. Some Open-Meteo service terms and rate limits may apply.

Keys are entered in the application's sidebar. Do not paste keys into source code, GitHub, screenshots, or public issue reports. They are not written to project files or a database. Groq and Tavily credentials are passed directly to their clients and are not written to project files or process-wide environment variables.

## Browser-based deployment (no local Python required)

1. Download and extract `TravelMate_AI_Groq.zip` on your computer.
2. Sign in to [GitHub](https://github.com/) and create a new repository.
3. Upload the six files directly into the repository root. Do not upload an enclosing project folder.
4. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
5. Select **Create app**, then choose your repository and branch.
6. Set the main file path to `app.py`.
7. In the deployment advanced settings, select Python **3.12** if the runtime selector is available.
8. Deploy the app.
9. Enter your Groq and Tavily keys in the app sidebar and press **Connect & Validate APIs**.

Streamlit Cloud's runtime controls can change; follow the currently displayed deployment settings if the Python selector is presented differently.

## Run locally (optional)

Python 3.12 is recommended. Install dependencies from `requirements.txt`, then run:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## How the agent works

For each submitted user turn, the app passes the bounded current conversation history to a CrewAI `TravelPlannerAgent`. The Groq-hosted GPT-OSS model decides which of the registered tools are relevant. The tools execute real HTTP/API calls when selected. A fresh Crew/CrewAI run is created per turn; chat continuity is provided by explicit session-state history.

- **Destination Search Tool:** Tavily search. Requires a Tavily key.
- **Weather Checker Tool:** Open-Meteo geocoding and forecast endpoints. No API key required.
- **Itinerary Generator Tool:** deterministic schedule template and illustrative budget allocation. No external pricing or booking data is claimed.

The activity panel reports completed CrewAI runs and tool result summaries exposed by the tool instances. It does not display private model reasoning.

## Important limitations

- This project does not book hotels, flights, tickets, or restaurants.
- It does not verify real-time opening hours, ticket prices, transport fares, or availability.
- Itinerary times and budget splits are planning suggestions, not quotes.
- Map markers are displayed only for candidate places whose coordinates are returned by Open-Meteo geocoding. If no place is successfully geocoded, the map is omitted.
- Short-term memory lasts only for the active Streamlit session. New Chat clears it; long-term memory is disabled.
- External API calls cannot be verified until you deploy/run the app with valid credentials and network access.

## Troubleshooting

- **Groq validation fails:** confirm the key is valid and the selected model is available to your account. Check your Groq Console limits if you receive a rate-limit response.
- **Tavily validation fails:** verify the key and account quota.
- **CrewAI/Groq model error:** confirm `crewai[litellm]` is installed and the model identifier is `groq/openai/gpt-oss-20b`.
- **Deployment build fails:** confirm Python 3.12 is selected and inspect Streamlit Cloud build logs for dependency resolution details.
