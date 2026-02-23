# guides/extra_data.py

import requests
from django.conf import settings

# Pull your API keys from settings
WEATHER_API_KEY = settings.WEATHER_API_KEY
EVENTBRITE_API_KEY = settings.EVENTBRITE_API_KEY
TRAVEL_ADVISORY_API_KEY = settings.TRAVEL_ADVISORY_API_KEY
EXCHANGE_RATES_API_KEY = settings.EXCHANGE_RATES_API_KEY

# 🌦️ WeatherAPI
def get_weather(city, month):
    url = "http://api.weatherapi.com/v1/forecast.json"
    params = {
        "key": WEATHER_API_KEY,
        "q": city,
        "days": 3,  # Short trip forecast
    }
    try:
        response = requests.get(url, params=params)
        data = response.json()
        forecast = data.get("forecast", {}).get("forecastday", [])
        if forecast:
            summaries = []
            for day in forecast:
                date = day.get("date")
                condition = day["day"]["condition"]["text"]
                avg_temp_c = day["day"]["avgtemp_c"]
                summaries.append(f"{date}: {condition}, {avg_temp_c}°C")
            return summaries
        else:
            return ["Weather forecast not available."]
    except Exception as e:
        return [f"Error fetching weather: {e}"]

# 🎟️ Eventbrite API
def get_events(city, month):
    url = "https://www.eventbriteapi.com/v3/events/search/"
    headers = {
        "Authorization": f"Bearer {EVENTBRITE_API_KEY}",
    }
    params = {
        "location.address": city,
        "start_date.keyword": "this_month",  # Simplify for now
        "sort_by": "date",
    }
    try:
        response = requests.get(url, headers=headers, params=params)
        data = response.json()
        events = data.get("events", [])[:5]
        event_list = []
        for event in events:
            event_list.append({
                "name": event.get("name", {}).get("text"),
                "url": event.get("url"),
                "start": event.get("start", {}).get("local"),
            })
        return event_list
    except Exception as e:
        return [{"name": "Error fetching events", "url": "#", "start": str(e)}]

# 🚨 Travel Advisory API
def get_travel_advisory(country_code):
    url = f"https://www.travel-advisory.info/api"
    try:
        response = requests.get(url)
        data = response.json()
        country_info = data.get("data", {}).get(country_code.upper(), {})
        return country_info.get("advisory", {}).get("message", "No travel advisory available.")
    except Exception as e:
        return f"Error fetching travel advisory: {e}"

# 💵 Exchange Rates API
def get_exchange_rate(base_currency="USD", target_currency="EUR"):
    url = f"https://v6.exchangerate-api.com/v6/{EXCHANGE_RATES_API_KEY}/pair/{base_currency}/{target_currency}"
    try:
        response = requests.get(url)
        data = response.json()
        return data.get("conversion_rate", None)
    except Exception as e:
        return None

