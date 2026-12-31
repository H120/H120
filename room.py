#!/usr/bin/env python3
"""Draw a tiny pixel room for a GitHub profile README.

The window shows the real weather in the city, the monitor scrolls the latest
public commits, the shelf holds books for Hossein's core tech stack, the clock shows the local time
and a dog sleeps through it all.

Writes room.svg next to this script (or to $OUT). Standard library only.

Environment:
  GH_USER      GitHub username (default: H120)
  LAT / LON    city coordinates for the weather (default: Tehran)
  CITY         label on the window sill (default: TEHRAN)
  GITHUB_TOKEN optional token (raises GitHub API rate limits)
"""
import json
import math
import os
import random
import sys
import urllib.parse
import urllib.request
import xml.sax.saxutils as sax
from datetime import datetime, timezone, timedelta

USER = os.environ.get("GH_USER", "H120")
LAT = float(os.environ.get("LAT", "35.7112"))
LON = float(os.environ.get("LON", "51.1953"))
CITY = os.environ.get("CITY", "TEHRAN")
TOKEN = os.environ.get("GITHUB_TOKEN") or ""
OUT = os.environ.get("OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "room.svg")
HERE = os.path.dirname(os.path.abspath(__file__))

MONO = "'Courier New', 'Liberation Mono', 'DejaVu Sans Mono', monospace"


def esc(s):
    return sax.escape(str(s), {'"': "&quot;"})


def get_json(url, accept="application/vnd.github+json"):
    headers = {"Accept": accept, "User-Agent": f"pixel-room ({USER})"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


# ---------------------------------------------------------------- data


LANG_COLORS = {
    "Java": ("#e0803a", "JAVA"),
    "JavaScript": ("#f0d043", "JS"),
    "TypeScript": ("#3f7fd6", "TS"),
    "CSS": ("#c04d8f", "CSS"),
    "HTML": ("#dd5a4f", "HTML"),
    "Shell": ("#5fb36b", "SH"),
    "Python": ("#9b7be0", "PY"),
    "C#": ("#7a9c3f", "C#"),
    "C++": ("#d6663f", "C++"),
    "PHP": ("#7d86c9", "PHP"),
    "Vue": ("#42b883", "VUE"),
    "Kotlin": ("#b07ae0", "KT"),
}
FALLBACK_COLORS = ["#4c8ee0", "#e0803a", "#5fb36b", "#c04d8f", "#dd5a4f", "#9b7be0"]

# Curated core stack books on the shelf (no Next.js, no iOS/Swift)
STACK_BOOKS = [
    ("REACT", "#61dafb", "#0d2533", 70),
    ("TS",    "#3178c6", "#ffffff", 64),
    ("RN",    "#3b5998", "#ffffff", 58),
    ("JS",    "#f0d043", "#3a2f10", 52),
    ("PLM",   "#e0803a", "#ffffff", 66),
    ("NODE",  "#5fb36b", "#ffffff", 50),
    ("CSS",   "#c04d8f", "#ffffff", 44),
]


def fetch_profile():
    user = get_json(f"https://api.github.com/users/{USER}")
    return user


def fetch_languages():
    try:
        repos = get_json(f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed")
    except Exception:
        return []
    totals = {}
    for r in repos:
        if r.get("fork"):
            continue
        try:
            d = get_json(r["languages_url"])
        except Exception:
            continue
        for k, v in d.items():
            if isinstance(v, int):
                totals[k] = totals.get(k, 0) + v
    return sorted(totals.items(), key=lambda kv: -kv[1])[:6]


def clean_msg(m):
    m = m.strip().split("\n")[0]
    m = "".join(ch if ch.isprintable() else " " for ch in m)
    return " ".join(m.split())


def fetch_commits(n=12):
    q = urllib.parse.quote(f"author:{USER}")
    url = f"https://api.github.com/search/commits?q={q}&sort=author-date&order=desc&per_page=40"
    try:
        d = get_json(url)
    except Exception:
        return []
    out = []
    seen = set()
    for it in d.get("items", []):
        repo = it["repository"]["name"]
        msg = clean_msg(it["commit"]["message"])
        if not msg or msg.lower().startswith("merge branch"):
            continue
        key = (repo, msg)
        if key in seen:
            continue
        seen.add(key)
        out.append((repo, msg))
        if len(out) >= n:
            break
    return out


def kind_of(code):
    if code in (0, 1):
        return "clear"
    if code == 2:
        return "partly"
    if code == 3:
        return "cloudy"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or 85 <= code <= 86:
        return "snow"
    if code >= 95:
        return "storm"
    return "cloudy"


def fetch_weather():
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}"
        "&current=temperature_2m,weather_code,is_day&timezone=Asia%2FTehran"
    )
    try:
        d = get_json(url, accept="application/json")
        cur = d["current"]
        return {
            "temp": round(cur["temperature_2m"]),
            "kind": kind_of(int(cur["weather_code"])),
            "day": int(cur["is_day"]) == 1,
            "time": datetime.fromisoformat(cur["time"]),
        }
    except Exception:
        now = datetime.now(timezone(timedelta(hours=3, minutes=30)))
        return {"temp": None, "kind": "cloudy", "day": 6 <= now.hour < 18, "time": now}


# ---------------------------------------------------------------- svg bits


def R(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{(" " + extra) if extra else ""}/>'


def T(x, y, s, size=11, fill="#ffffff", weight="400", anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" fill="{fill}"{(" " + extra) if extra else ""}>'
        f"{esc(s)}</text>"
    )


def sky_for(kind, day):
    table = {
        ("clear", True): ("#5fa9dd", "#cfdbe8", "#ffd75e"),
        ("clear", False): ("#16213a", "#8f9cb8", None),
        ("partly", True): ("#77b3da", "#d7e0ea", "#ffd75e"),
        ("partly", False): ("#1b2640", "#8e9ab5", None),
        ("cloudy", True): ("#8ea3b7", "#c2ccd6", "#ffd75e"),
        ("cloudy", False): ("#2a3244", "#5b6579", None),
        ("rain", True): ("#5d7186", "#8e9aa9", None),
        ("rain", False): ("#243044", "#4d596e", None),
        ("snow", True): ("#9fb3c6", "#cfdae4", None),
        ("snow", False): ("#2c3a52", "#5b6a82", None),
        ("storm", True): ("#4a5a70", "#7b8798", None),
        ("storm", False): ("#1e283a", "#414c60", None),
        ("fog", True): ("#8e9aa8", "#c2cad3", None),
        ("fog", False): ("#2b3342", "#586173", None),
    }
    return table.get((kind, day), ("#77b3da", "#d7e0ea", "#ffd75e"))


def cloud_group(x, y, s, fill, dx, dur, begin):
    return (
        f'<g transform="translate({x},{y}) scale({s})">'
        f'<g><animateTransform attributeName="transform" type="translate" values="0,0;{dx},0" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
        f'<g fill="{fill}">'
        + R(0, 12, 56, 12, fill)
        + R(8, 4, 32, 12, fill)
        + R(16, 0, 16, 8, fill)
        + R(44, 8, 14, 8, fill)
        + R(20, 20, 28, 4, fill, 'opacity="0.6"')
        + "</g></g></g>"
    )


def build(user, langs, commits, weather):
    rnd = random.Random(120)
    kind, day, temp, now = weather["kind"], weather["day"], weather["temp"], weather["time"]
    sky, cloud, sun = sky_for(kind, day)
    name = (user.get("name") or USER).upper()
    out = []
    A = out.append

    A('<svg xmlns="http://www.w3.org/2000/svg" width="880" height="448" viewBox="0 0 880 448" role="img" '
      f'aria-label="A tiny pixel room: the window shows the weather in {esc(CITY.title())}, the screen shows the latest commits, the shelf holds books for my core tech stack, and a dog sleeps on the floor.">')
    A("<title>Pixel room</title>")
    A("<defs>")
    A('<clipPath id="win"><rect x="36" y="36" width="98" height="80"/><rect x="146" y="36" width="98" height="80"/>'
      '<rect x="36" y="128" width="98" height="80"/><rect x="146" y="128" width="98" height="80"/></clipPath>')
    A('<clipPath id="scr"><rect x="338" y="104" width="244" height="136"/></clipPath>')
    A("</defs>")

    # wall
    A(R(0, 0, 880, 344, "#262c40"))
    for x in range(0, 880, 48):
        A(R(x, 0, 24, 344, "#2a3147"))

    # floor
    A(R(0, 344, 880, 104, "#513626"))
    A(R(0, 344, 880, 4, "#5f412e"))
    for y in (372, 396, 422):
        A(R(0, y, 880, 2, "#3d2819"))
    joints = {344: [130, 418, 690, 822], 372: [60, 300, 540, 764], 396: [176, 452, 648], 422: [96, 340, 596, 808]}
    for top, xs in joints.items():
        bottom = min(top + 24, 448)
        for x in xs:
            A(R(x, top + 2, 2, bottom - top - 2, "#3d2819"))

    # ---------------- window
    A(R(24, 24, 232, 196, "#3a2a1e"))
    A(R(24, 24, 232, 4, "#4b3626"))
    A('<g clip-path="url(#win)">')
    A(R(36, 36, 208, 172, sky))

    if day and sun and kind in ("clear", "partly"):
        A(f'<circle cx="212" cy="64" r="13" fill="{sun}"/>')
        for a in range(0, 360, 45):
            ra = math.radians(a)
            x1 = 212 + 17 * math.sin(ra)
            y1 = 64 - 17 * math.cos(ra)
            x2 = 212 + 23 * math.sin(ra)
            y2 = 64 - 23 * math.cos(ra)
            A(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{sun}" stroke-width="3"/>')
    if (not day) and kind in ("clear", "partly"):
        A('<circle cx="212" cy="62" r="14" fill="#f4f0d0"/>')
        A('<circle cx="207" cy="57" r="3" fill="#e2ddb6"/>')
        A('<circle cx="217" cy="67" r="2" fill="#e2ddb6"/>')
        A('<circle cx="215" cy="55" r="1.5" fill="#e2ddb6"/>')

    if kind in ("clear", "partly") and not day:
        stars = [(52, 52), (74, 84), (100, 48), (118, 92), (60, 140), (98, 160), (156, 58),
                 (178, 96), (222, 146), (196, 168), (162, 150), (230, 56)]
        for i, (sx, sy) in enumerate(stars):
            A(f'<rect x="{sx}" y="{sy}" width="2" height="2" fill="#dfe8ff">'
              f'<animate attributeName="opacity" values="0.3;1;0.3" dur="{2.4 + (i % 4) * 0.8:.1f}s" '
              f'begin="{i * 0.35:.2f}s" repeatCount="indefinite"/></rect>')

    if kind in ("partly", "cloudy", "rain", "snow", "storm", "fog"):
        cf = cloud if day else ("#aeb9cc" if kind == "partly" else cloud)
        A(cloud_group(62, 44, 1.0, cf, -36, 64, "0s"))
        A(cloud_group(168, 128, 0.8, cf, 28, 92, "0s"))
        if kind in ("cloudy", "rain", "snow", "storm"):
            A(cloud_group(120, 96, 1.0, cf, -30, 52, "0s"))

    if kind in ("rain", "storm"):
        for i in range(18):
            pane = i % 2
            px = (44 if pane == 0 else 154) + (i * 29) % 76
            dur = rnd.choice([0.75, 0.9, 1.05, 1.2])
            beg = round(rnd.uniform(0, 1.2), 2)
            A(f'<rect x="{px}" y="30" width="2" height="9" fill="#b7d6f2" opacity="0.75">'
              f'<animate attributeName="y" values="26;214" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/></rect>')
    if kind == "snow":
        for i in range(18):
            pane = i % 2
            px = (42 if pane == 0 else 152) + (i * 31) % 78
            dur = rnd.choice([4.5, 5.5, 6.5, 7.5])
            beg = round(rnd.uniform(0, 5), 2)
            A(f'<rect x="{px}" y="30" width="3" height="3" fill="#eef4fb" opacity="0.9">'
              f'<animate attributeName="y" values="26;212" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
              f'<animate attributeName="x" values="{px};{px + 6};{px}" dur="{dur / 2:.1f}s" begin="{beg}s" repeatCount="indefinite"/></rect>')
    if kind == "fog":
        for i, (fy, fd, fb) in enumerate([(60, 26, 0), (100, 34, -8), (148, 30, -4)]):
            A(f'<g><animateTransform attributeName="transform" type="translate" values="0,0;40,0;0,0" dur="{fd}s" begin="{fb}s" repeatCount="indefinite"/>'
              + R(20, fy, 240, 10, "#d7dee8", 'opacity="0.28"') + "</g>")
    if kind == "storm":
        A('<rect x="36" y="36" width="208" height="172" fill="#ffffff" opacity="0">'
          '<animate attributeName="opacity" values="0;0;0.65;0;0.25;0;0" keyTimes="0;0.42;0.46;0.5;0.54;0.58;1" '
          'dur="7s" repeatCount="indefinite"/></rect>')
    A("</g>")
    # mullions + inner shadow
    A(R(134, 36, 12, 172, "#3a2a1e"))
    A(R(36, 116, 208, 12, "#3a2a1e"))

    # sill with the city and temperature
    A(R(14, 220, 252, 14, "#4a3220"))
    A(R(14, 220, 252, 3, "#5b3e29"))
    label = f"{CITY} · {temp}°C" if temp is not None else CITY
    A(T(26, 231, label, 11, "#d9c7a3", "700", extra='letter-spacing="1"'))

    # ---------------- plant (floor, left of desk)
    A(R(120, 286, 64, 12, "#a85a3c"))
    A(R(128, 298, 48, 46, "#8f4a30"))
    A(R(134, 302, 6, 42, "#7c3f28"))
    A(R(152, 234, 8, 52, "#3d8a4c"))
    A(R(110, 250, 44, 12, "#3d8a4c"))
    A(R(156, 264, 46, 12, "#3d8a4c"))
    A(R(124, 224, 40, 12, "#4b9c5b"))
    A(R(120, 236, 20, 12, "#4b9c5b"))

    # ---------------- desk
    A(R(270, 270, 380, 12, "#6d4b31"))
    A(R(270, 270, 380, 3, "#7f5a3c"))
    A(R(292, 282, 16, 62, "#5b3e28"))
    A(R(612, 282, 16, 62, "#5b3e28"))

    # lamp
    A(R(278, 264, 42, 8, "#2a3038", 'rx="3"'))
    A(R(295, 196, 6, 68, "#3a4048"))
    A('<polygon points="276,204 326,204 348,270 254,270" fill="#ffe58a" opacity="0.06"/>')
    A(R(268, 184, 58, 18, "#e6c24f"))
    A(R(268, 200, 58, 4, "#c9a23a"))

    # monitor
    A(R(330, 96, 260, 152, "#15181d", 'rx="6"'))
    A(R(338, 104, 244, 136, "#0d181d"))
    A(R(444, 248, 32, 18, "#232830"))
    A(R(410, 264, 100, 8, "#2a3038", 'rx="3"'))
    # screen text
    rows = [[("$ git log --oneline", "#4f9f80")]]
    for repo, msg in commits:
        s = f"{repo}: {msg}"
        if len(s) > 34:
            s = s[:31].rstrip() + "..."
        if s.startswith(repo + ": "):
            rows.append([(repo + ":", "#63b4ff"), (s[len(repo) + 1:], "#8ee0ad")])
        else:
            rows.append([(s, "#8ee0ad")])
    if len(rows) == 1:
        rows.append([("(no public commits yet)", "#4f9f80")])
    n = len(rows)
    lh = 15
    A('<g clip-path="url(#scr)">')
    A('<g>')
    A(f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -{n * lh}" dur="{n * 2:.0f}s" repeatCount="indefinite"/>')
    for copy in range(2):
        for i, parts in enumerate(rows):
            y = 120 + (copy * n + i) * lh
            tsp = "".join(f'<tspan fill="{c}">{esc(t)}</tspan>' for t, c in parts)
            A(f'<text x="346" y="{y}" font-family="{MONO}" font-size="11">{tsp}</text>')
    A("</g></g>")

    # plaque above the monitor
    pw = max(200, len(name) * 22 + 56)
    px = 460 - pw // 2
    A(R(px + 4, 36, pw, 46, "#000000", 'opacity="0.25"'))
    A(R(px, 32, pw, 46, "#f2e9d2"))
    A(f'<rect x="{px + 4}" y="36" width="{pw - 8}" height="38" fill="none" stroke="#d9cfb4" stroke-width="2"/>')
    A(T(460, 65, name, 28, "#1e2433", "700", "middle", extra='letter-spacing="5"'))

    # keyboard, mouse, mug
    A(R(366, 272, 144, 10, "#23272e", 'rx="2"'))
    A(R(372, 276, 132, 2, "#3b4350"))
    A(R(524, 270, 16, 11, "#2c323b", 'rx="4"'))
    A(R(596, 246, 28, 24, "#ddd5c4", 'rx="3"'))
    A(R(598, 246, 24, 4, "#5a3a24"))
    A('<rect x="622" y="252" width="8" height="12" fill="none" stroke="#ddd5c4" stroke-width="3"/>')

    # ---------------- shelves, right
    A(R(668, 172, 190, 8, "#6b4630"))
    A(R(668, 172, 190, 2, "#7d553a"))
    A(R(668, 246, 190, 8, "#6b4630"))
    A(R(668, 246, 190, 2, "#7d553a"))

    # core tech stack books (curated)
    bx = 678
    for short, color, ink, h in STACK_BOOKS:
        A(R(bx, 172 - h, 20, h, color, 'rx="1"'))
        A(R(bx, 172 - h, 20, 3, "#ffffff", 'opacity="0.28"'))
        A(R(bx, 172 - h + 7, 20, 2, "#000000", 'opacity="0.18"'))
        A(R(bx, 172 - 14, 20, 2, "#000000", 'opacity="0.12"'))
        A(f'<text x="{bx + 13}" y="{172 - 8}" transform="rotate(-90 {bx + 13} {172 - 8})" '
          f'font-family="{MONO}" font-size="9.5" font-weight="700" fill="{ink}" fill-opacity="0.95" '
          f'letter-spacing="0.8">{esc(short)}</text>')
        bx += 24

    # cactus on the lower shelf
    A(R(690, 226, 34, 8, "#a85a3c"))
    A(R(696, 234, 22, 12, "#8f4a30"))
    A(R(700, 200, 14, 26, "#4c9a5a", 'rx="6"'))
    A(R(690, 208, 12, 6, "#4c9a5a", 'rx="3"'))
    A(R(712, 214, 12, 6, "#4c9a5a", 'rx="3"'))
    # little gold trophies on the lower shelf
    for i in range(3):
        tx = 778 + i * 24
        A(R(tx, 226, 14, 10, "#e6c24f", 'rx="2"'))
        A(R(tx + 5, 236, 4, 6, "#e6c24f"))
        A(R(tx + 2, 242, 10, 4, "#c9a23a", 'rx="1"'))

    # ---------------- clock
    cx, cy = 763, 56
    A(f'<circle cx="{cx}" cy="{cy}" r="26" fill="#f2eede" stroke="#1f2430" stroke-width="5"/>')
    for a in (0, 90, 180, 270):
        ra = math.radians(a)
        A(f'<line x1="{cx + 19 * math.sin(ra):.1f}" y1="{cy - 19 * math.cos(ra):.1f}" '
          f'x2="{cx + 22 * math.sin(ra):.1f}" y2="{cy - 22 * math.cos(ra):.1f}" stroke="#1f2430" stroke-width="2"/>')
    hh, mm = now.hour % 12, now.minute
    ha = math.radians((hh + mm / 60) * 30)
    ma = math.radians(mm * 6)
    A(f'<line x1="{cx}" y1="{cy}" x2="{cx + 11 * math.sin(ha):.1f}" y2="{cy - 11 * math.cos(ha):.1f}" stroke="#1f2430" stroke-width="3.5" stroke-linecap="round"/>')
    A(f'<line x1="{cx}" y1="{cy}" x2="{cx + 17 * math.sin(ma):.1f}" y2="{cy - 17 * math.cos(ma):.1f}" stroke="#1f2430" stroke-width="2.5" stroke-linecap="round"/>')
    A(f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy - 20}" stroke="#d9534f" stroke-width="1.5">'
      f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="60s" repeatCount="indefinite"/></line>')
    A(f'<circle cx="{cx}" cy="{cy}" r="2.8" fill="#1f2430"/>')

    # ---------------- dog, sleeping on the floor (curled golden pup with floppy ears & collar)
    # rug / dog bed pad underneath
    A(R(672, 412, 152, 14, "#3b4252", 'rx="7"'))
    A(R(676, 414, 144, 6, "#4c566a", 'rx="3"'))
    # curled fluffy tail (left)
    A(R(678, 394, 24, 12, "#c68b52", 'rx="6"'))
    A(R(674, 386, 14, 14, "#e0aa70", 'rx="7"'))
    # torso
    A(R(694, 382, 86, 36, "#c68b52", 'rx="16"'))
    # lighter chest / belly patch
    A(R(712, 402, 54, 14, "#e8c89e", 'rx="7"'))
    # subtle back fur patch
    A(R(708, 382, 40, 12, "#b57a44", 'rx="6"'))
    # tucked front paw (resting under chin)
    A(R(756, 408, 22, 10, "#e8c89e", 'rx="5"'))
    A(R(794, 408, 20, 10, "#e8c89e", 'rx="5"'))
    # red collar + little gold tag
    A(R(766, 392, 14, 22, "#c94a4a", 'rx="4"'))
    A(R(776, 406, 7, 7, "#f0c850", 'rx="3.5"'))
    # head
    A(R(768, 362, 48, 42, "#d89c60", 'rx="15"'))
    # floppy ears (distinctive dog silhouette)
    A(R(760, 368, 15, 28, "#7c4a26", 'rx="7"'))
    A(R(808, 368, 15, 28, "#7c4a26", 'rx="7"'))
    # cream snout / muzzle
    A(R(779, 386, 26, 16, "#efd3ad", 'rx="7"'))
    # closed happy eyes
    A('<path d="M778 379 q4 4 8 0" stroke="#2d1e12" stroke-width="2.2" fill="none" stroke-linecap="round"/>')
    A('<path d="M798 379 q4 4 8 0" stroke="#2d1e12" stroke-width="2.2" fill="none" stroke-linecap="round"/>')
    # eyebrows (cute pup touch)
    A(R(779, 372, 6, 3, "#a86e3b", 'rx="1.5"'))
    A(R(799, 372, 6, 3, "#a86e3b", 'rx="1.5"'))
    # dark button nose
    A(R(788, 388, 9, 6, "#231a14", 'rx="3"'))
    A(R(790, 389, 2, 2, "#6c5d52", 'rx="1"'))
    # tiny peaceful smile
    A('<path d="M788 397 q4 3 8 0" stroke="#5e3a20" stroke-width="1.6" fill="none" stroke-linecap="round"/>')
    # z z z
    for i, (zx, zy, zs) in enumerate([(818, 368, 11), (830, 354, 13), (844, 338, 16)]):
        d = 3.6
        A(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;6 -20" dur="{d}s" '
          f'begin="{i * 1.2}s" repeatCount="indefinite"/>'
          f'<text x="{zx}" y="{zy}" font-family="{MONO}" font-size="{zs}" font-weight="700" fill="#d8dee9" opacity="0">'
          f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.15;0.6;1" dur="{d}s" begin="{i * 1.2}s" repeatCount="indefinite"/>Z</text></g>')

    A("</svg>")
    return "\n".join(out)


def main():
    cache = os.path.join(HERE, "data.json")
    if "--offline" in sys.argv and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            d = json.load(f)
        user, langs, commits = d["user"], [tuple(x) for x in d["langs"]], [tuple(x) for x in d["commits"]]
        weather = dict(d["weather"])
        weather["time"] = datetime.fromisoformat(weather["time"])
    else:
        user = {}
        try:
            user = fetch_profile()
        except Exception as e:
            print("profile fetch failed:", e)
        langs = fetch_languages()
        commits = fetch_commits()
        weather = fetch_weather()
        with open(cache, "w", encoding="utf-8") as f:
            json.dump({"user": user, "langs": langs, "commits": commits,
                       "weather": dict(weather, time=weather["time"].isoformat())}, f, ensure_ascii=False, indent=1)
    svg = build(user, langs, commits, weather)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {OUT} ({len(svg)} bytes) · name={user.get('name')} langs={[l for l, _ in langs]} "
          f"commits={len(commits)} weather={weather['kind']} {weather['temp']}°C day={weather['day']}")


if __name__ == "__main__":
    main()
