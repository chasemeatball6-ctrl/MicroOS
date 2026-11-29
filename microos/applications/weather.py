"""MOS Weather: current conditions and 7-day forecast from open-meteo.com
(free, no API key).  Needs internet.  The last result is cached on disk so
the home-screen widget can show it without any network polling."""
import json
import os
import time
import urllib.parse
import urllib.request

import pygame

from ..core import paths, util
from ..core.config import atomic_write_json
from ..launcher.appbase import App as BaseApp
from ..settings.form import Form

CODES = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Rime fog", 51: "Light drizzle",
         53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
         71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Showers", 81: "Showers", 82: "Heavy showers",
         85: "Snow showers", 86: "Snow showers", 95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail"}
CACHE = lambda: os.path.join(paths.CACHE_DIR, "weather.json")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MicroOS-Weather/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def geocode(name):
    d = _get("https://geocoding-api.open-meteo.com/v1/search?count=5&format=json&name=" + urllib.parse.quote(name))
    return [(r["name"], r.get("country", ""), r["latitude"], r["longitude"]) for r in d.get("results", [])]


def forecast(lat, lon, units, city):
    q = {"latitude": lat, "longitude": lon, "current": "temperature_2m,weather_code,wind_speed_10m,relative_humidity_2m",
         "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", "timezone": "auto"}
    if units == "imperial":
        q["temperature_unit"] = "fahrenheit"
        q["wind_speed_unit"] = "mph"
    d = _get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))
    cur = d.get("current", {})
    res = {"city": city, "ts": time.time(), "desc": CODES.get(cur.get("weather_code"), ""),
           "current": {"temperature": cur.get("temperature_2m"), "wind": cur.get("wind_speed_10m"),
                       "humidity": cur.get("relative_humidity_2m")},
           "daily": [{"day": dd, "max": mx, "min": mn, "desc": CODES.get(c, ""), "rain": pr}
                     for dd, mx, mn, c, pr in zip(d["daily"]["time"], d["daily"]["temperature_2m_max"], d["daily"]["temperature_2m_min"],
                                                  d["daily"]["weather_code"], d["daily"].get("precipitation_probability_max") or [None] * 7)]}
    atomic_write_json(CACHE(), res)
    return res


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.data = None
        try:
            with open(CACHE()) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            pass
        self.task = None
        self.search = ""
        self.geo = None

    def open(self, intent=None):
        s = self.settings
        if s["weather.lat"] is not None and (not self.data or time.time() - self.data.get("ts", 0) > 1800):
            self.refresh()

    def refresh(self):
        s = self.settings
        self.task = util.Task(forecast, s["weather.lat"], s["weather.lon"], s["weather.units"], s["weather.city"])

    def draw(self, ui, rect):
        t = ui.t
        s = self.settings
        content, act = self.header(ui, rect, "Weather", [("loc", "search"), ("refresh", "refresh")])
        if act == "refresh" and s["weather.lat"] is not None:
            self.refresh()
        elif act == "refresh":
            self.toast("Choose a location first")
        elif act == "loc":
            self.geo = []
        if self.task and self.task.done:
            if self.task.error:
                self.toast("Weather unavailable: %s" % self.task.error[:80])
            elif self.task.result:
                if isinstance(self.task.result, list):
                    self.geo = self.task.result
                else:
                    self.data = self.task.result
            self.task = None
        if self.geo is not None or s["weather.lat"] is None:
            return self.draw_search(ui, content)
        if not self.data:
            if self.task:
                ui.spinner(content.center)
            else:
                ui.empty(content, "weather", "No data", "Connect to the internet and tap refresh.")
            return
        d = self.data
        unit = "°F" if s["weather.units"] == "imperial" else "°C"
        f = Form(ui, content, "wx:main")

        def hero(r):
            ui.icon("weather", (r.x + ui.dp(50), r.centery), 52, t["accent"])
            ui.label("%s%s" % (round(d["current"]["temperature"] or 0), unit), r.x + ui.dp(100), r.centery - ui.dp(2), 40,
                     t["text"], True, anchor="bl")
            ui.label("%s · %s" % (d["city"], d["desc"]), r.x + ui.dp(100), r.centery + ui.dp(4), 13, t["text2"], anchor="tl",
                     maxw=r.w - ui.dp(110))
        f.custom(ui.dp(110), hero)
        f.info("Humidity", "%s%%" % d["current"].get("humidity"))
        f.info("Wind", "%s %s" % (d["current"].get("wind"), "mph" if unit == "°F" else "km/h"))
        f.section("7-day forecast")
        for day in d["daily"]:
            dname = time.strftime("%a %d", time.strptime(day["day"], "%Y-%m-%d"))
            sub = day["desc"] + (" · rain %s%%" % day["rain"] if day.get("rain") is not None else "")
            f.row(dname, sub, "weather", "%s° / %s°" % (round(day["max"]), round(day["min"])), enabled=False)
        f.text("Updated %s · data: open-meteo.com" % time.strftime("%d %b %H:%M", time.localtime(d["ts"])))
        f.finish()

    def draw_search(self, ui, content):
        s = self.settings
        f = Form(ui, content, "wx:search")
        f.section("Location")
        self.search, sub = f.field(self.search, "City name, e.g. London")
        if f.button("Search", "filled", icon="search") or sub:
            if self.search.strip():
                self.task = util.Task(geocode, self.search.strip())
            else:
                self.toast("Type a city name first")
        units = f.segmented("Units", [("metric", "°C, km/h"), ("imperial", "°F, mph")], s["weather.units"])
        if units != s["weather.units"]:
            s.set("weather.units", units)
        if self.task:
            f.custom(ui.dp(40), lambda r: ui.spinner(r.center, 10))
        for name, country, lat, lon in self.geo or []:
            if f.row(name, country, "globe_s"):
                s.set("weather.city", name)
                s.set("weather.lat", lat)
                s.set("weather.lon", lon)
                self.geo = None
                self.refresh()
        f.text("Weather uses the free open-meteo.com service and needs an internet connection. Only the city "
               "coordinates are sent.")
        f.finish()
