import json
import math
from typing import Type, Any
import requests
from pydantic import BaseModel, Field
from crewai.tools import BaseTool


class DestinationSearchInput(BaseModel):
    query: str = Field(..., description="Destination and travel information to search for.")


class DestinationSearchTool(BaseTool):
    name: str = "Destination Search Tool"
    description: str = (
        "Search the web for tourist attractions, historical places, restaurants, "
        "and current travel information. Use for up-to-date destination research."
    )
    args_schema: Type[BaseModel] = DestinationSearchInput
    api_key: str = ""
    last_result: Any = None

    def _run(self, query: str) -> str:
        if not self.api_key:
            return "Tavily API key is not configured. Ask the user to add it in the sidebar."
        try:
            from tavily import TavilyClient
            response = TavilyClient(api_key=self.api_key).search(
                query=query, search_depth="basic", max_results=6,
                include_answer=True,
            )
            results = response.get("results", [])
            compact = [{
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": (r.get("content", "") or "")[:900],
            } for r in results]
            self.last_result = {"query": query, "count": len(compact)}
            return json.dumps({
                "answer": response.get("answer", ""),
                "results": compact,
            }, ensure_ascii=False)
        except Exception as exc:
            self.last_result = {"error": str(exc)[:200]}
            return f"Tavily search failed: {type(exc).__name__}: {str(exc)[:300]}"


class WeatherInput(BaseModel):
    location: str = Field(..., description="City or place name, for example Murree or Islamabad.")
    forecast_days: int = Field(3, ge=1, le=7, description="Number of forecast days, 1 to 7.")


class WeatherCheckerTool(BaseTool):
    name: str = "Weather Checker Tool"
    description: str = (
        "Get current weather and daily forecast using Open-Meteo. Use for weather "
        "questions and weather-aware travel suggestions. No API key is required."
    )
    args_schema: Type[BaseModel] = WeatherInput
    last_result: Any = None

    def _run(self, location: str, forecast_days: int = 3) -> str:
        try:
            geo = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": location, "count": 1, "language": "en", "format": "json"},
                timeout=15,
            )
            geo.raise_for_status()
            places = geo.json().get("results", [])
            if not places:
                return f"No geocoding result found for {location!r}; weather unavailable."
            place = places[0]
            weather = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "forecast_days": max(1, min(int(forecast_days), 7)),
                    "timezone": "auto",
                },
                timeout=20,
            )
            weather.raise_for_status()
            data = weather.json()
            self.last_result = {"location": place.get("name"), "forecast_days": forecast_days}
            return json.dumps({
                "place": {k: place.get(k) for k in ("name", "admin1", "country", "latitude", "longitude")},
                "timezone": data.get("timezone"),
                "current": data.get("current", {}),
                "daily": data.get("daily", {}),
                "source": "Open-Meteo",
            }, ensure_ascii=False)
        except Exception as exc:
            self.last_result = {"error": str(exc)[:200]}
            return f"Open-Meteo request failed: {type(exc).__name__}: {str(exc)[:300]}"


class ItineraryInput(BaseModel):
    destination: str = Field(..., description="Trip destination.")
    duration_days: int = Field(..., ge=1, le=21, description="Trip length in days.")
    budget_pkr: int = Field(0, ge=0, description="Total trip budget in PKR; use 0 if unknown.")
    interests: str = Field("general sightseeing", description="Interests such as history, nature, food.")
    available_time: str = Field("09:00-18:00", description="Daily available time window.")
    existing_itinerary: str = Field(..., description="Existing itinerary text to revise. For a new trip, pass an empty string.")
    change_request: str = Field(..., description="Requested changes to the existing itinerary. For a new trip, pass an empty string.")


class ItineraryGeneratorTool(BaseTool):
    name: str = "Itinerary Generator Tool"
    description: str = (
        "Create or modify a practical day-by-day itinerary from destination, trip length, "
        "budget, interests and available time. All costs are planning estimates, not verified prices."
    )
    args_schema: Type[BaseModel] = ItineraryInput
    last_result: Any = None

    def _run(self, destination: str, duration_days: int, budget_pkr: int = 0,
             interests: str = "general sightseeing", available_time: str = "09:00-18:00",
             existing_itinerary: str = "", change_request: str = "") -> str:
        if not destination.strip():
            return "Destination is required."
        try:
            days = max(1, min(int(duration_days), 21))
            budget = max(0, int(budget_pkr))
            interest_list = [x.strip() for x in interests.split(",") if x.strip()]
            if not interest_list:
                interest_list = ["general sightseeing"]
            slots = [
                ("09:00–11:00", "Morning visit", "Choose a major attraction aligned with your interests."),
                ("11:30–13:00", "Explore and learn", "Visit a nearby cultural, historical, or natural point of interest."),
                ("14:00–16:00", "Afternoon experience", "Choose a second nearby attraction or relaxed activity."),
                ("16:30–18:00", "Evening time", "Enjoy a viewpoint, local market, or rest depending on conditions."),
            ]
            lines = [
                f"Planning outline: {days} day(s) in {destination}.",
                f"Interests: {', '.join(interest_list)}. Available time: {available_time}.",
                f"Total budget provided: {budget:,} PKR." if budget else "Budget: not provided.",
                "All cost figures are estimates only; confirm transport, entry fees, and accommodation locally.",
            ]
            for day in range(1, days + 1):
                lines.append(f"\nDAY {day}")
                for time, title, generic in slots:
                    interest = interest_list[(day - 1 + slots.index((time, title, generic))) % len(interest_list)]
                    lines.append(f"- {time} | {title}: {generic} Focus: {interest}.")
            if budget:
                # A transparent illustrative allocation, not a price quote.
                allocations = {
                    "Accommodation (35%)": round(budget * .35),
                    "Food (25%)": round(budget * .25),
                    "Local transport (20%)": round(budget * .20),
                    "Activities (10%)": round(budget * .10),
                    "Buffer (10%)": budget - round(budget * .35) - round(budget * .25) - round(budget * .20) - round(budget * .10),
                }
                lines.append("\nIllustrative budget allocation (estimates, not verified prices):")
                lines.extend(f"- {k}: {v:,} PKR" for k, v in allocations.items())
            if existing_itinerary or change_request:
                lines.append("\nModification request: " + (change_request or "Update the supplied itinerary."))
                lines.append("Existing plan supplied: " + (existing_itinerary[:1200] or "No existing itinerary text supplied."))
                lines.append("Use this outline as a revised draft and adjust the day blocks to the requested change.")
            self.last_result = {"destination": destination, "days": days, "budget_pkr": budget}
            return "\n".join(lines)
        except Exception as exc:
            self.last_result = {"error": str(exc)[:200]}
            return f"Itinerary generation failed: {type(exc).__name__}: {str(exc)[:250]}"


def geocode_places(names):
    """Optional map helper. Returns only coordinates confirmed by Open-Meteo geocoding."""
    found = []
    for name in names[:8]:
        try:
            r = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": name, "count": 1, "language": "en", "format": "json"},
                timeout=8,
            )
            r.raise_for_status()
            result = r.json().get("results", [])
            if result:
                p = result[0]
                found.append({
                    "name": p.get("name", name),
                    "lat": p["latitude"],
                    "lon": p["longitude"],
                    "country": p.get("country", ""),
                })
        except requests.RequestException:
            continue
    return found
