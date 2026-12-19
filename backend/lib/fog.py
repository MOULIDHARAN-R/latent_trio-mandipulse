"""Fog engine (CONTEXT.md section 6.2): Open-Meteo visibility on the feeder highways -> multiplier + banner.

This is a transparent heuristic, not a prediction model:
  min visibility over the next 3 hours across all feeder points
    < 200 m      -> x1.15, dense-fog banner
    200-1000 m   -> x1.07, moderate-fog banner
    > 1000 m     -> x1.00, no banner
  min temperature < 10 C -> cold-wave hint for leafy greens.

assess() is pure (no network, no AWS) so it is easy to test. fetch_point() calls Open-Meteo (free, no key).
"""
import json
import urllib.parse
import urllib.request

OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
HOURS_AHEAD = 3
DENSE_M = 200
MODERATE_M = 1000
COLD_C = 10

COLD_MESSAGE = "🥶 Cold wave: leafy greens wilt faster. Buy them for same-day use."
SIM_PREFIX = "Simulated fog for demo: "


def fetch_point(lat, lon, timeout=8):
    """Next HOURS_AHEAD hours of visibility (m) and temperature (C) at one point.

    Returns {"visibility": [..], "temperature": [..]} (None values dropped).
    """
    query = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon,
        "hourly": "visibility,temperature_2m",
        "forecast_hours": 6,
        "timezone": "Asia/Kolkata",
    })
    with urllib.request.urlopen(f"{OPEN_METEO}?{query}", timeout=timeout) as r:
        hourly = json.loads(r.read().decode("utf-8")).get("hourly", {})
    vis = [v for v in (hourly.get("visibility") or [])[:HOURS_AHEAD] if v is not None]
    temp = [t for t in (hourly.get("temperature_2m") or [])[:HOURS_AHEAD] if t is not None]
    return {"visibility": vis, "temperature": temp}


def multiplier_for(visibility_m):
    if visibility_m is None:
        return 1.0
    if visibility_m < DENSE_M:
        return 1.15
    if visibility_m <= MODERATE_M:
        return 1.07
    return 1.0


def fog_message(visibility_m, route):
    if visibility_m is None or visibility_m > MODERATE_M:
        return None
    if visibility_m < DENSE_M:
        return (f"🌫️ Dense fog on {route}: trucks likely delayed 2–4 h. "
                "Early-morning prices may run higher.")
    return f"🌫️ Moderate fog on {route}: possible delays."


def assess(readings, simulate_vis=None, simulate_temp=None):
    """Turn per-point readings into an alert.

    readings: [{"name", "visibility": [m...], "temperature": [C...]}] (a point may have empty lists if its call failed)
    simulate_vis / simulate_temp: demo override, applied to the worst point (or "demo route" if none).
    Returns dict: minVisibilityM, worstPoint, multiplier, active, message, minTempC, coldMessage, simulated.
    """
    worst_vis, worst_point = None, None
    min_temp = None
    for p in readings:
        if p.get("visibility"):
            v = min(p["visibility"])
            if worst_vis is None or v < worst_vis:
                worst_vis, worst_point = v, p.get("name")
        if p.get("temperature"):
            t = min(p["temperature"])
            min_temp = t if min_temp is None else min(min_temp, t)

    simulated = simulate_vis is not None or simulate_temp is not None
    if simulate_vis is not None:
        worst_vis = float(simulate_vis)
        worst_point = worst_point or (readings[0].get("name") if readings else None) or "the feeder highway"
    if simulate_temp is not None:
        min_temp = float(simulate_temp)

    mult = multiplier_for(worst_vis)
    message = fog_message(worst_vis, worst_point or "the feeder highway")
    if message and simulate_vis is not None:
        message = SIM_PREFIX + message
    cold = COLD_MESSAGE if min_temp is not None and min_temp < COLD_C else None
    if cold and simulate_temp is not None:
        cold = "Simulated for demo: " + cold

    return {
        "minVisibilityM": None if worst_vis is None else round(worst_vis),
        "worstPoint": worst_point,
        "multiplier": mult,
        "active": mult > 1.0,
        "message": message,
        "minTempC": None if min_temp is None else round(min_temp, 1),
        "coldMessage": cold,
        "simulated": simulated,
    }
