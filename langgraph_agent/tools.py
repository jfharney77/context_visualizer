import requests
from langchain_core.tools import tool

WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Light rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Light snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Moderate showers", 82: "Violent showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


@tool
def get_weather(city: str) -> str:
    """Get the current weather for a city. Returns temperature, conditions, humidity, and wind speed."""
    try:
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "en"},
            timeout=10,
        ).json()

        if not geo.get("results"):
            return f"Could not find city: {city}"

        loc = geo["results"][0]
        name = loc["name"]
        country = loc.get("country", "")

        weather = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": loc["latitude"],
                "longitude": loc["longitude"],
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            },
            timeout=10,
        ).json()

        cur = weather["current"]
        desc = WEATHER_CODES.get(cur["weather_code"], f"Code {cur['weather_code']}")
        return (
            f"Weather in {name}, {country}: {desc}. "
            f"Temperature: {cur['temperature_2m']}°C, "
            f"Humidity: {cur['relative_humidity_2m']}%, "
            f"Wind: {cur['wind_speed_10m']} km/h."
        )
    except Exception as e:
        return f"Error fetching weather: {e}"
