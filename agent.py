from typing import Any

from crewai import Agent, Crew, LLM, Process, Task
from tools import DestinationSearchTool, WeatherCheckerTool, ItineraryGeneratorTool, geocode_places


def validate_groq(api_key: str, model: str = "openai/gpt-oss-20b"):
    """Perform a real Groq generation request; returns (success, message)."""
    if not api_key or not api_key.strip():
        return False, "API key is empty."
    try:
        from groq import Groq
        client = Groq(api_key=api_key.strip())
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with exactly: TravelMate connection successful"}],
        )
        generated = response.choices[0].message.content or ""
        if generated.strip():
            return True, "Groq generation request succeeded."
        return False, "Groq returned an empty response."
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:240]}"


def validate_tavily(api_key: str):
    """Perform a real Tavily search request; returns (success, message)."""
    if not api_key or not api_key.strip():
        return False, "API key is empty."
    try:
        from tavily import TavilyClient
        result = TavilyClient(api_key=api_key.strip()).search(
            query="official tourism attractions Pakistan", max_results=1
        )
        return True, f"Tavily search succeeded ({len(result.get('results', []))} result(s))."
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:240]}"


def run_travel_agent(user_message: str, history: str, groq_api_key: str,
                     tavily_api_key: str, model: str = "groq/openai/gpt-oss-20b"):
    """Create a fresh CrewAI run for each turn; conversation context is passed explicitly."""
    if not groq_api_key or not groq_api_key.strip():
        raise ValueError("Groq API key is required.")

    # Pass credentials directly to their clients; avoid process-wide environment mutation.
    llm = LLM(
        model=model,
        api_key=groq_api_key.strip(),
        timeout=60,
    )
    tools = [
        DestinationSearchTool(api_key=tavily_api_key.strip() if tavily_api_key else ""),
        WeatherCheckerTool(),
        ItineraryGeneratorTool(),
    ]
    agent = Agent(
        role="Intelligent Travel Planning Assistant",
        goal=(
            "Understand travel requests, choose and execute the appropriate tools, "
            "and produce practical, personalized, honest travel guidance."
        ),
        backstory=(
            "You are TravelPlannerAgent. You use live search for current destination "
            "information, Open-Meteo for weather, and the itinerary tool for schedules. "
            "Never claim a tool ran unless you actually called it. Clearly label estimates."
        ),
        llm=llm,
        tools=tools,
        verbose=False,
        allow_delegation=False,
        max_iter=8,
    )
    task = Task(
        description=(
            "Conversation context (most recent first/last as shown):\n"
            "{conversation_history}\n\n"
            "Current user request:\n{user_request}\n\n"
            "Instructions:\n"
            "- Use Destination Search for current attractions, restaurants, or travel facts.\n"
            "- Use Weather Checker for weather questions or weather-sensitive advice.\n"
            "- Use Itinerary Generator for itinerary creation or modifications.\n"
            "- When calling Itinerary Generator, ALWAYS provide every argument: destination, duration_days, budget_pkr, interests, available_time, existing_itinerary, and change_request.\n"
            "- For a NEW trip, set existing_itinerary and change_request to empty strings; do not omit them.\n"
            "- For a modification, provide both the existing plan and the requested changes.\n"
            "- For multi-city travel planning, use Destination Search to research relevant places and practical transport/accommodation context before composing the itinerary.\n"
            "- Use one or more tools when relevant; do not fabricate tool results.\n"
            "- For a general question, answer directly and use search when current facts matter.\n"
            "- Include useful source URLs returned by search.\n"
            "- Be clear when an API key is missing and a tool cannot be used.\n"
            "- Keep the response well structured and useful."
        ),
        expected_output=(
            "A clear, conversational travel-planning response grounded in tool outputs, "
            "with itinerary or weather details when requested and source links where available."
        ),
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    result = crew.kickoff(inputs={
        "conversation_history": history or "No previous messages in this chat.",
        "user_request": user_message,
    })

    # Only report tool executions surfaced by CrewAI's actual task output / tool usage.
    events = [{"event": "CrewAI agent run completed", "detail": "TravelPlannerAgent processed the current request."}]
    for tool in tools:
        try:
            calls = getattr(tool, "last_result", None)
            if calls:
                events.append({"event": f"{tool.name} executed", "detail": str(calls)[:260]})
        except Exception:
            pass
    events.append({"event": "Final response generated", "detail": "Groq response returned by CrewAI."})
    answer = str(result)
    candidates = []
    for source in (user_message, answer):
        for pattern in (r"\b(?:to|in|around|near|visit)\s+([A-Z][A-Za-z .'-]{2,35})",
                        r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b"):
            candidates.extend(m.group(1).strip(" .,!?:;") for m in __import__("re").finditer(pattern, source))
    excluded = {"TravelMate AI", "Day One", "Day Two", "Day Three", "PKR", "Gemini"}
    candidates = list(dict.fromkeys(x for x in candidates if x not in excluded))[:8]
    map_places = geocode_places(candidates)
    if map_places:
        events.append({"event": "Map locations geocoded", "detail": f"{len(map_places)} location(s) with coordinates confirmed by Open-Meteo geocoding."})
    return answer, events, map_places
