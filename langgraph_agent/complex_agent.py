#!/usr/bin/env python3
"""Multi-city travel research agent — designed to fill ~50% of qwen2.5's 32k context window.

Makes 4 tool calls per city across 6 cities (24 total) plus a long final report.
Run this, then load state_complex.json in the Context Visualizer.

Usage:
    python complex_agent.py
"""

import hashlib
import json
import os
import random
import warnings
from datetime import datetime
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning, module="langgraph")
warnings.filterwarnings("ignore", message=".*create_react_agent.*")
warnings.filterwarnings("ignore", message=".*allowed_objects.*")

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.prebuilt import create_react_agent

from tools import get_weather  # reuse existing weather tool

load_dotenv(Path(__file__).parent / ".env")

MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
CONTEXT_WINDOWS = {
    "qwen2.5": 32_768,
    "llama3.2": 131_072,
    "llama3.1": 131_072,
    "mistral": 32_768,
}

STATE_FILE = Path(__file__).parent / "state_complex.json"

CITIES = ["Paris", "Tokyo", "New York", "London", "Sydney", "Singapore"]

SYSTEM_PROMPT = """\
You are a senior travel intelligence analyst for a luxury travel consultancy. \
You compile comprehensive city briefings for high-net-worth clients.

Your research list for this briefing: Paris, Tokyo, New York, London, Sydney, Singapore.

INSTRUCTIONS — follow exactly:
1. For EACH of the 6 cities, call ALL four tools in this order:
   a. get_weather        — current conditions
   b. get_city_info      — background, geography, economy, culture
   c. get_news_digest    — recent headlines and local developments
   d. get_travel_advisory — safety level, health, visa, practical tips

2. Do NOT skip any city or any tool. Complete all 24 tool calls before writing.

3. After all research is complete, write a COMPREHENSIVE COMPARATIVE REPORT including:
   - Executive summary (3-4 paragraphs)
   - Weather comparison table and seasonal travel recommendations
   - Economic and cultural highlights per city (2-3 sentences each)
   - Current events affecting travelers (cite specific headlines)
   - Safety overview with advisory levels ranked
   - Recommendations for four traveler profiles:
       * Business Executive
       * Family with Young Children
       * Solo Budget Traveler
       * Luxury Seeker
   - Final ranked list: best city to visit THIS month, with reasoning

Your report must be detailed, data-driven, and at least 600 words.\
"""


# ── Tool 1: City info via Wikipedia ──────────────────────────────────────────

@tool
def get_city_info(city: str) -> str:
    """Get comprehensive background information about a city: geography, economy, culture, history."""
    try:
        slug = city.replace(" ", "_")
        r = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}",
            headers={"User-Agent": "ContextVisualizer/1.0"},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            coords = data.get("coordinates", {})
            lat = coords.get("lat", "N/A")
            lon = coords.get("lon", "N/A")
            extract = data.get("extract", "No information available.")
            desc = data.get("description", "")
            return (
                f"=== CITY PROFILE: {city.upper()} ===\n"
                f"Description: {desc}\n"
                f"Coordinates: {lat}°, {lon}°\n\n"
                f"{extract}"
            )
        return f"City profile unavailable for {city} (HTTP {r.status_code})."
    except Exception as e:
        return f"Could not retrieve city info for {city}: {e}"


# ── Tool 2: Synthetic news digest ─────────────────────────────────────────────

NEWS_TEMPLATES = [
    (
        "City Council Approves Major Infrastructure Package",
        "{city}'s municipal government passed a landmark infrastructure spending bill worth "
        "$2.1–3.4 billion, targeting public transit expansion, road resurfacing, and "
        "high-speed digital connectivity upgrades across all districts. The package is "
        "funded through municipal bonds and federal grants and is expected to create "
        "12,000–18,000 jobs over three years. Environmental groups praised the inclusion "
        "of 40 kilometers of new protected cycling lanes and 15 new urban green corridors."
    ),
    (
        "{industry} Sector Posts Record-Breaking Quarter",
        "Leading firms in {city}'s {industry} sector reported combined revenues 16–22% "
        "above analyst forecasts, citing robust domestic demand and recovering export "
        "markets. Employment in the sector reached a decade high, with particular "
        "strength in technology-adjacent roles. Business confidence surveys show "
        "executives planning to increase capital expenditure by an average of 14% over "
        "the next fiscal year, signaling sustained momentum into the coming quarters."
    ),
    (
        "International Tourism Surges Past Pre-Pandemic Records",
        "{city}'s tourism authority confirmed that visitor arrivals have now exceeded "
        "2019 benchmarks by 8%, with hotel occupancy averaging 89% citywide. The "
        "{landmark} district recorded its highest single-day visitor count since "
        "records began. Short-term rental platforms report bookings up 31% year-on-year, "
        "prompting renewed debate among city planners about housing availability and "
        "sustainable tourism management frameworks."
    ),
    (
        "Climate Action Plan Targets 2035 Carbon Neutrality",
        "{city} officials unveiled an accelerated environmental strategy committing to "
        "full carbon neutrality by 2035, a decade ahead of the previous target. Key "
        "measures include banning new fossil-fuel vehicle registrations from 2028, "
        "mandatory net-zero building standards for all new developments over 500m², "
        "and an urban reforestation program planting 500,000 trees in underserved "
        "neighborhoods. The plan has been praised by international climate bodies as "
        "a benchmark for large metropolitan areas."
    ),
    (
        "New Rapid Transit Corridor Breaks Ground",
        "Construction began on a major new transit line linking {city}'s outer suburbs "
        "to the central business district. The 24-kilometer corridor with 16 stations "
        "is scheduled for completion in 2028. Once operational, transport modelers "
        "project it will remove 45,000 daily car journeys and reduce average commute "
        "times by 22 minutes. The project is the largest public works undertaking in "
        "the city in over two decades and has generated significant community engagement "
        "over station design and local heritage considerations."
    ),
    (
        "International Arts Festival Draws Global Audiences",
        "{city} concluded its annual international arts and culture festival to "
        "widespread acclaim, with participants from 52 countries and an estimated "
        "420,000 attendees over twelve days. Economic impact modeling suggests the "
        "event injected approximately $160 million into the local economy through "
        "accommodation, dining, and retail. City planners are already in discussions "
        "to expand next year's edition, with proposals to extend the program to "
        "satellite venues in neighboring districts."
    ),
    (
        "Property Market Shows Signs of Stabilization",
        "After 18 months of elevated volatility, {city}'s residential property market "
        "is showing clear signs of stabilization according to the latest quarterly "
        "index. Median sale prices held steady within a 2% band for the third "
        "consecutive quarter, while days-on-market increased to 34 from a pandemic-era "
        "low of 11. Analysts attribute the cooling primarily to central bank rate "
        "policy, while noting that undersupply in inner-city rental markets continues "
        "to place upward pressure on rents for mid-tier apartments."
    ),
    (
        "Tech Startup Ecosystem Attracts Record Venture Funding",
        "{city} startups raised a combined $4.2 billion in venture capital during the "
        "first three quarters of the year, a 38% increase year-on-year and a new "
        "annual record. Deep tech, climate tech, and health technology led deal volume, "
        "with 14 companies achieving unicorn status. The city's main innovation precinct "
        "reported 97% occupancy, prompting local government to fast-track approvals "
        "for a second 85,000m² expansion to accommodate overflow demand from "
        "high-growth firms unable to find suitable premises."
    ),
]

CITY_META = {
    "Paris":     {"industry": "luxury goods and fashion", "landmark": "Eiffel Tower"},
    "Tokyo":     {"industry": "technology and robotics",  "landmark": "Shibuya"},
    "New York":  {"industry": "finance and media",        "landmark": "Midtown Manhattan"},
    "London":    {"industry": "financial services",       "landmark": "the City of London"},
    "Sydney":    {"industry": "resources and finance",    "landmark": "Sydney Harbour"},
    "Singapore": {"industry": "shipping and trade",       "landmark": "Marina Bay"},
}


@tool
def get_news_digest(city: str) -> str:
    """Get a digest of recent news headlines and developments for a city."""
    seed = int(hashlib.md5(city.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    meta = CITY_META.get(city, {"industry": "commerce", "landmark": "city centre"})
    today = datetime.now().strftime("%B %d, %Y")

    items = rng.sample(NEWS_TEMPLATES, 5)
    lines = [f"=== NEWS DIGEST: {city.upper()} — {today} ===\n"]
    for i, (headline, body) in enumerate(items, 1):
        h = headline.format(city=city, **meta)
        b = body.format(city=city, **meta)
        lines.append(f"{i}. {h}\n   {b}\n")

    return "\n".join(lines)


# ── Tool 3: Travel advisory ───────────────────────────────────────────────────

ADVISORY_DATA = {
    "Paris": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "8.1 / 10",
        "concerns": [
            "Pickpocketing targeting tourists near the Eiffel Tower, Louvre, and on Métro lines 1 and 4",
            "Occasional transit strikes (check RATP alerts before travel)",
            "Scam artists operating petition and bracelet scams near tourist sites",
        ],
        "health": "No vaccinations required. Tap water safe. Excellent hospital network; EHIC/GHIC cards honoured for EU/UK nationals.",
        "visa": "Schengen visa-free for 90/180 days: US, UK, Canada, Australia. ETIAS authorization required from 2025.",
        "emergency": "Emergency: 112 | Police: 17 | Medical: 15 | Fire: 18",
        "tips": ["Carry a photocopy of your passport.", "Validate Métro tickets before boarding.", "Pharmacies display a green cross and offer free basic medical advice."],
    },
    "Tokyo": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "9.4 / 10",
        "concerns": [
            "Earthquake and tsunami risk — familiarise yourself with hotel evacuation procedures",
            "Typhoon season July–October: monitor Japan Meteorological Agency advisories",
        ],
        "health": "No vaccinations required. Tap water excellent. National health insurance does not cover visitors; comprehensive travel insurance strongly recommended.",
        "visa": "Visa-free 90 days: US, UK, Canada, Australia, EU. eVisa system in pilot expansion for select nationals.",
        "emergency": "Emergency: 110 (police) / 119 (fire & ambulance). Japan Visitor Hotline: 050-3816-2787",
        "tips": ["Cash still preferred in many restaurants and smaller shops.", "IC card (Suica/Pasmo) simplifies transit payments.", "Queue etiquette strictly observed — stand to the left on escalators."],
    },
    "New York": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "7.6 / 10",
        "concerns": [
            "Petty theft in crowded transit hubs and tourist areas",
            "Traffic and pedestrian safety — jaywalking fines enforced in Midtown",
            "Weather extremes: heatwaves in summer, nor'easters in winter",
        ],
        "health": "No vaccinations required. Healthcare costs are extremely high — comprehensive travel insurance mandatory. CVS and Walgreens pharmacies ubiquitous.",
        "visa": "ESTA required for VWP countries (UK, EU, Australia, Japan). Canadian citizens enter visa-free.",
        "emergency": "Emergency: 911 | NYC non-emergency: 311",
        "tips": ["Tip 18–22% at restaurants.", "Tap water is excellent — among the best in the US.", "MetroCard or OMNY contactless for subway and buses."],
    },
    "London": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "7.9 / 10",
        "concerns": [
            "Pickpocketing on the Tube, particularly on Central and Jubilee lines",
            "Moped-enabled phone snatching in central areas — keep devices away from street edges",
            "Occasional protest activity around Westminster affecting transit",
        ],
        "health": "No vaccinations required. NHS provides emergency treatment to visitors. Private GP walk-in clinics available throughout Zone 1.",
        "visa": "UK ETA required from 2025 for EU, US, Canadian, Australian nationals (£10, 2-year multi-entry). No visa required for short stays under 6 months.",
        "emergency": "Emergency: 999 or 112 | Non-emergency police: 101",
        "tips": ["Oyster card or contactless payment on all TfL services.", "Drive/cycle on the left.", "Pubs close at 11pm in most areas — last orders bell signals 10 minutes."],
    },
    "Sydney": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "8.7 / 10",
        "concerns": [
            "UV radiation: Australia has the world's highest melanoma rates — SPF 50+ essential",
            "Rip currents at ocean beaches — swim only between the red and yellow flags",
            "Bushfire smoke events in summer can trigger air quality warnings",
        ],
        "health": "Hepatitis A recommended for rural travel. Healthcare of high quality; Reciprocal Health Care Agreement covers UK and some EU nationals for essential treatment.",
        "visa": "eVisitor (651) or ETA (601) required for most nationalities; applied online. NZA citizens have special entry rights.",
        "emergency": "Emergency: 000 | Police non-emergency: 131 444",
        "tips": ["Opal card for all public transit.", "BYO (bring your own alcohol) restaurants common — check licence before ordering.", "Tipping 10% appreciated but not expected."],
    },
    "Singapore": {
        "level": 1, "level_text": "Exercise Normal Precautions",
        "safety_score": "9.6 / 10",
        "concerns": [
            "Strict laws on chewing gum, jaywalking, littering, and drug possession — penalties are severe",
            "High heat and humidity year-round; dengue fever risk in some residential areas",
        ],
        "health": "Yellow fever vaccination certificate required if arriving from endemic country. Tap water is among the world's safest. Excellent private and public healthcare.",
        "visa": "Visa-free 30–90 days: US, UK, EU, Australia, Canada. Social Visit Pass issued on arrival.",
        "emergency": "Emergency: 999 (police) / 995 (fire & ambulance) | Tourist hotline: 1800-736-2000",
        "tips": ["EZ-Link card for MRT and buses.", "Hawker centres offer exceptional food from SGD 3–6 per dish.", "Air conditioning is pervasive — carry a light layer indoors."],
    },
}

GENERIC_ADVISORY = {
    "level": 2, "level_text": "Exercise Increased Caution",
    "safety_score": "6.5 / 10",
    "concerns": ["Research local conditions before travel", "Keep valuables secure"],
    "health": "Consult your doctor 6–8 weeks before departure. Comprehensive travel insurance recommended.",
    "visa": "Check your country's official travel portal for current visa requirements.",
    "emergency": "Emergency: 112 (international standard)",
    "tips": ["Register with your embassy on arrival for extended stays.", "Keep digital copies of all documents."],
}


@tool
def get_travel_advisory(city: str) -> str:
    """Get travel advisory level, safety information, health requirements, visa rules, and practical tips for a city."""
    adv = ADVISORY_DATA.get(city, GENERIC_ADVISORY)
    concerns = "\n".join(f"  • {c}" for c in adv["concerns"])
    tips = "\n".join(f"  • {t}" for t in adv["tips"])
    return (
        f"=== TRAVEL ADVISORY: {city.upper()} ===\n"
        f"Advisory Level : {adv['level']} — {adv['level_text']}\n"
        f"Safety Score   : {adv['safety_score']}\n\n"
        f"SAFETY CONCERNS\n{concerns}\n\n"
        f"HEALTH & MEDICAL\n  {adv['health']}\n\n"
        f"VISA REQUIREMENTS\n  {adv['visa']}\n\n"
        f"EMERGENCY CONTACTS\n  {adv['emergency']}\n\n"
        f"PRACTICAL TIPS\n{tips}"
    )


# ── Agent setup ───────────────────────────────────────────────────────────────

def serialize_message(msg) -> dict:
    content = msg.content if isinstance(msg.content, str) else (
        " ".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in msg.content)
        if isinstance(msg.content, list) else str(msg.content)
    )
    entry = {"role": msg.type, "content": content}
    if hasattr(msg, "tool_calls") and msg.tool_calls:
        entry["tool_calls"] = [{"name": tc["name"], "args": tc["args"]} for tc in msg.tool_calls]
    if hasattr(msg, "name") and msg.name:
        entry["tool_name"] = msg.name
    return entry


def main():
    print(f"Model  : {MODEL}")
    print(f"Ollama : {OLLAMA_BASE_URL}")
    print(f"Cities : {', '.join(CITIES)}")
    print(f"Tools  : get_weather, get_city_info, get_news_digest, get_travel_advisory")
    print(f"Target : ~16,000 tokens (~50% of {CONTEXT_WINDOWS.get(MODEL, 32768):,})\n")
    print("Running agent (this will take a few minutes)...\n")

    llm = ChatOllama(model=MODEL, base_url=OLLAMA_BASE_URL)
    tools = [get_weather, get_city_info, get_news_digest, get_travel_advisory]
    agent = create_react_agent(llm, tools)

    task = (
        "Compile a comprehensive travel intelligence briefing for these six cities: "
        "Paris, Tokyo, New York, London, Sydney, Singapore. "
        "Follow the system instructions exactly — research all four data points for every city, "
        "then write the full comparative report."
    )

    result = agent.invoke({
        "messages": [
            ("system", SYSTEM_PROMPT),
            ("user", task),
        ]
    })

    messages = result["messages"]

    # Print summary
    tool_calls = sum(
        1 for m in messages
        if hasattr(m, "tool_calls") and m.tool_calls
    )
    print(f"\nDone — {len(messages)} messages, {tool_calls} tool calls")

    # Export state
    state = {
        "model": MODEL,
        "context_window_tokens": CONTEXT_WINDOWS.get(MODEL, 32_768),
        "timestamp": datetime.now().isoformat(),
        "query": task,
        "cities": CITIES,
        "messages": [serialize_message(m) for m in messages],
        "tools": ["get_weather", "get_city_info", "get_news_digest", "get_travel_advisory"],
    }
    STATE_FILE.write_text(json.dumps(state, indent=2))
    print(f"State  → {STATE_FILE}")
    print(f"\nLoad in the visualizer:\n  {STATE_FILE}")


if __name__ == "__main__":
    main()
