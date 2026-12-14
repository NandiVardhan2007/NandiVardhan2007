#!/usr/bin/env python3
"""Generate animated GitHub profile README SVG cards into profile/cards/.

Every card is a standalone SVG safe for GitHub's <img> sandbox:
- Zero JavaScript; only inline <style> CSS keyframes and SMIL animations.
- Fonts (Bricolage Grotesque 500/700/800 and Fragment Mono 400) subset with
  fontTools to the exact characters each card uses, embedded as base64 WOFF.
- Exact text width measurement from each font's hmtx table.
- Brand logos from simple-icons path data in profile/icons.json.
- Respects @media (prefers-reduced-motion: reduce) and STATIC=1 mode.
"""

from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & Environment
# ---------------------------------------------------------------------------
PROFILE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PROFILE_DIR.parent
CARDS_DIR = PROFILE_DIR / "cards"
FONTS_DIR = PROFILE_DIR / "fonts"
ICONS_PATH = PROFILE_DIR / "icons.json"
DATA_DIR = ROOT_DIR / "data"

STATIC = os.environ.get("STATIC", "0") == "1"
USERNAME = os.environ.get("GH_PROFILE_USER", "NandiVardhan2007")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Design Tokens (Charcoal + Warm Cream + Tangerine/Butter/Sage/Blush)
# ---------------------------------------------------------------------------
BG_CARD = "#0F1012"
BG_ELEVATED = "#16181C"
BG_MUTED = "#1C1E22"
BORDER = "#26292E"
BORDER_SOFT = "#32363D"

TEXT = "#F3EEE6"
MUTED = "#A29C94"
DARK_TEXT = "#141311"
DARK_MUTED = "#3A352F"

TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"

HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]

FULL_W = 1280
HALF_W = 630
RADIUS = 18

FONT_SANS = "'Bricolage Grotesque', system-ui, -apple-system, sans-serif"
FONT_MONO = "'Fragment Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_SPECS = {
    "sans500": ("Bricolage Grotesque", "normal", 500, FONTS_DIR / "bricolage-500.woff"),
    "sans700": ("Bricolage Grotesque", "normal", 700, FONTS_DIR / "bricolage-700.woff"),
    "sans800": ("Bricolage Grotesque", "normal", 800, FONTS_DIR / "bricolage-800.woff"),
    "mono400": ("Fragment Mono", "normal", 400, FONTS_DIR / "fragment-mono-400.woff"),
}

# ---------------------------------------------------------------------------
# User Profile Configuration
# ---------------------------------------------------------------------------
PROFILE_INFO = {
    "name": "Nandi Vardhan",
    "username": USERNAME,
    "roles": [
        "Systems & Software Engineer",
        "Rust & C++ Audio Engineer",
        "Native Android Builder",
        "Local AI & Tooling Dev",
    ],
    "location": "Kakinada, India",
    "college": "B.Tech IT · Aditya COE (2024–2028)",
    "learning": "Rust · Android NDK · Local AI",
    "status": "shipping",
    "email": "nandivardhan.dev@gmail.com",
    "linkedin": "https://www.linkedin.com/in/nandivardhanreddy007/",
    "leetcode": "https://leetcode.com/u/Nandu_2007_/",
    "codechef": "https://www.codechef.com/users/nandu_2007",
    "gfg": "https://www.geeksforgeeks.org/profile/nandu07",
    "hackerrank": "https://www.hackerrank.com/profile/nandu_2007",
    "portfolio": "https://nandu-portfolio.onrender.com",
    "github": f"https://github.com/{USERNAME}",
}

PROJECTS = [
    {
        "slug": "harmonix",
        "repo": "Harmonix-Releases",
        "desc": "Native Android audio engine in Jetpack Compose backed by a sub-4.2ms Rust & C++ DSP core.",
        "lang": "Kotlin",
        "lang_color": TANGERINE,
        "tech": ["kotlin", "rust", "cplusplus", "android"],
        "color": TANGERINE,
        "url": f"https://github.com/{USERNAME}/Harmonix-Releases",
        "stars": 14,
        "forks": 3,
    },
    {
        "slug": "gloom",
        "repo": "GLOOM",
        "desc": "Low-level Win32 desktop continuity layer with 144 FPS physics and Android WebSocket bridge.",
        "lang": "Rust",
        "lang_color": BLUSH,
        "tech": ["rust", "tauri", "typescript", "android"],
        "color": BLUSH,
        "url": f"https://github.com/{USERNAME}/GLOOM",
        "stars": 11,
        "forks": 2,
    },
    {
        "slug": "smart-apply",
        "repo": "Smart-Apply",
        "desc": "Real-time voice AI interview simulator with ATS resume tailoring and sandboxed code runner.",
        "lang": "TypeScript",
        "lang_color": SAGE,
        "tech": ["typescript", "react", "nodedotjs", "tailwindcss"],
        "color": SAGE,
        "url": f"https://github.com/{USERNAME}/Smart-Apply",
        "stars": 9,
        "forks": 2,
    },
    {
        "slug": "tokito",
        "repo": "Tokito",
        "desc": "100% on-device neural endpoint security monitor inspecting syscalls across Android and Linux.",
        "lang": "Kotlin",
        "lang_color": BUTTER,
        "tech": ["kotlin", "python", "onnx", "linux"],
        "color": BUTTER,
        "url": f"https://github.com/{USERNAME}/Tokito",
        "stars": 8,
        "forks": 1,
    },
]

# 36 tools across 3 tilted 3D rings (12 per ring)
TECH_RINGS = [
    {
        "title": "01 // SYSTEMS & LANGUAGES",
        "color": TANGERINE,
        "direction": 1,
        "duration": 26,
        "items": [
            "rust", "cplusplus", "c", "kotlin", "typescript", "javascript",
            "python", "go", "gnubash", "html5", "css", "sqlite",
        ],
    },
    {
        "title": "02 // FRAMEWORKS & AI",
        "color": BUTTER,
        "direction": -1,
        "duration": 30,
        "items": [
            "android", "jetpackcompose", "react", "nextdotjs", "nodedotjs", "tauri",
            "tailwindcss", "pytorch", "onnx", "fastapi", "vite", "electron",
        ],
    },
    {
        "title": "03 // INFRA & TOOLING",
        "color": SAGE,
        "direction": 1,
        "duration": 34,
        "items": [
            "docker", "git", "github", "githubactions", "linux", "postgresql",
            "redis", "nginx", "cloudflare", "vercel", "figma", "neovim",
        ],
    },
]

# ---------------------------------------------------------------------------
# Font Loading, hmtx Measurement & Subsetting
# ---------------------------------------------------------------------------
_FONT_CACHE: dict[str, tuple[TTFont, dict[int, int], dict[str, tuple[int, int]], int]] = {}


def _load_font(font_key: str):
    if font_key not in _FONT_CACHE:
        _, _, _, path = FONT_SPECS[font_key]
        tt = TTFont(str(path))
        cmap = tt.getBestCmap() or {}
        hmtx = tt["hmtx"].metrics
        upem = tt["head"].unitsPerEm
        _FONT_CACHE[font_key] = (tt, cmap, hmtx, upem)
    return _FONT_CACHE[font_key]


def measure_text(text: str, font_key: str, font_size: float) -> float:
    """Measure exact text width in px using the font's hmtx table."""
    _, cmap, hmtx, upem = _load_font(font_key)
    space_adv = hmtx.get(cmap.get(32, ""), (upem * 0.35, 0))[0]
    total = 0.0
    for ch in text:
        gid = cmap.get(ord(ch))
        if gid and gid in hmtx:
            total += hmtx[gid][0]
        else:
            total += space_adv
    return (total / upem) * font_size


def wrap_text(text: str, font_key: str, font_size: float, max_width: float) -> list[str]:
    """Greedy word-wrap using exact hmtx widths."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if measure_text(cand, font_key, font_size) <= max_width:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def subset_font_b64(font_key: str, chars: set[str]) -> str:
    """Subset a WOFF font to the exact characters used and return base64 string."""
    _, _, _, path = FONT_SPECS[font_key]
    unicodes = sorted({ord(c) for c in chars} | {32})
    options = ft_subset.Options()
    options.flavor = "woff"
    options.desubroutinize = True
    options.hinting = False
    font = TTFont(str(path))
    subsetter = ft_subset.Subsetter(options=options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build_font_faces(used_chars: dict[str, set[str]]) -> str:
    """Build @font-face rules for only the fonts & characters used in a card."""
    rules: list[str] = []
    for key, chars in used_chars.items():
        if not chars:
            continue
        family, style, weight, _ = FONT_SPECS[key]
        b64 = subset_font_b64(key, chars)
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(rules)


class CharTracker:
    """Tracks characters per font_key so each SVG embeds minimal subsetted fonts."""

    def __init__(self) -> None:
        self.used: dict[str, set[str]] = {k: set() for k in FONT_SPECS}

    def add(self, font_key: str, text: str) -> str:
        self.used[font_key].update(text)
        return text


def esc(s: Any) -> str:
    """Escape XML special characters including &."""
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------------------
# Icons & Colour Utilities
# ---------------------------------------------------------------------------
def load_icons() -> dict[str, dict[str, str]]:
    with open(ICONS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


ICONS = load_icons()


def adjust_brand_hex(hex_str: str, for_light_bg: bool = True) -> str:
    """Darken very light brand colours on cream balls, or brighten very dark ones on dark cards."""
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if for_light_bg and lum > 0.68:
        factor = 0.42
        r, g, b = int(r * factor), int(g * factor), int(b * factor)
    elif not for_light_bg and lum < 0.22:
        r = min(255, int(r + (243 - r) * 0.65))
        g = min(255, int(g + (238 - g) * 0.65))
        b = min(255, int(b + (230 - b) * 0.65))
    return f"#{r:02X}{g:02X}{b:02X}"


def icon_svg(slug: str, x: float, y: float, size: float, fill: str, opacity: float = 1.0) -> str:
    """Render a 24x24 simple-icons path scaled to `size` at (x, y)."""
    info = ICONS.get(slug)
    if not info:
        return ""
    scale = size / 24.0
    op = f' opacity="{opacity:.2f}"' if opacity < 0.999 else ""
    return (
        f'<g transform="translate({x:.2f},{y:.2f}) scale({scale:.4f})">'
        f'<path d="{esc(info["path"])}" fill="{fill}"{op}/></g>'
    )


# ---------------------------------------------------------------------------
# GitHub GraphQL, Achievements Scraper & Avatar Fetcher
# ---------------------------------------------------------------------------
def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> bytes:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _sample_fallback_data() -> dict[str, Any]:
    """Deterministic fallback data (also reads data/contributions.json if present)."""
    contrib_path = DATA_DIR / "contributions.json"
    if contrib_path.exists():
        with open(contrib_path, "r", encoding="utf-8") as f:
            c = json.load(f)
        if c.get("days"):
            days = [
                {
                    "date": d["date"],
                    "count": int(d.get("count", 0)),
                    "level": int(d.get("level", 0)),
                }
                for d in c["days"]
            ]
        else:
            weeks = c.get("weeks", [])
            days = []
            for w in weeks:
                for d in w.get("contributionDays", []):
                    days.append({
                        "date": d["date"],
                        "count": d["contributionCount"],
                        "level": d.get("level", 0),
                    })
        total = c.get("total_contributions", sum(d["count"] for d in days))
    else:
        today = dt.date.today()
        start = today - dt.timedelta(days=364)
        days = []
        for i in range(365):
            cur = start + dt.timedelta(days=i)
            cnt = (i * 7 + (i % 5) * 3) % 14 if i % 3 != 0 else 0
            lvl = 0 if cnt == 0 else min(5, 1 + cnt // 3)
            days.append({"date": cur.isoformat(), "count": cnt, "level": lvl})
        total = sum(d["count"] for d in days)

    return {
        "source": "sample",
        "avatar_url": f"https://avatars.githubusercontent.com/{USERNAME}",
        "followers": 28,
        "following": 19,
        "repos": 16,
        "stars": 42,
        "commits": max(total, 635),
        "prs": 24,
        "issues": 14,
        "contributed_to": 6,
        "years": 2,
        "created_at": "2024-06-15",
        "total_contributions": total,
        "days": days,
        "languages": [
            {"name": "Rust", "bytes": 420000, "color": TANGERINE},
            {"name": "Kotlin", "bytes": 350000, "color": BUTTER},
            {"name": "TypeScript", "bytes": 280000, "color": SAGE},
            {"name": "C++", "bytes": 190000, "color": BLUSH},
            {"name": "Python", "bytes": 140000, "color": "#C4B5A3"},
        ],
    }


def fetch_github_data() -> dict[str, Any]:
    """Fetch live profile data via GitHub GraphQL API, falling back cleanly."""
    data = _sample_fallback_data()
    if not GITHUB_TOKEN:
        return data

    query = """
    query($login: String!) {
      user(login: $login) {
        avatarUrl
        createdAt
        followers { totalCount }
        following { totalCount }
        repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
          totalCount
          nodes {
            stargazerCount
            languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]) {
          totalCount
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "NandiVardhan2007-Profile-Renderer",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        u = res.get("data", {}).get("user")
        if not u:
            return data

        level_map = {
            "NONE": 0,
            "FIRST_QUARTILE": 1,
            "SECOND_QUARTILE": 2,
            "THIRD_QUARTILE": 3,
            "FOURTH_QUARTILE": 4,
        }
        cal = u["contributionsCollection"]["contributionCalendar"]
        days = []
        for w in cal["weeks"]:
            for d in w["contributionDays"]:
                cnt = d["contributionCount"]
                lvl = level_map.get(d["contributionLevel"], 0)
                if cnt > 20:
                    lvl = 5
                days.append({"date": d["date"], "count": cnt, "level": lvl})

        repos_nodes = u["repositories"]["nodes"]
        stars = sum(r["stargazerCount"] for r in repos_nodes)
        lang_bytes: dict[str, int] = {}
        for r in repos_nodes:
            for edge in r["languages"]["edges"]:
                name = edge["node"]["name"]
                lang_bytes[name] = lang_bytes.get(name, 0) + edge["size"]

        palette = [TANGERINE, BUTTER, SAGE, BLUSH, "#C4B5A3", "#8E8A83"]
        top_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
        languages = [
            {"name": n, "bytes": b, "color": palette[i % len(palette)]}
            for i, (n, b) in enumerate(top_langs)
        ]

        created_str = u["createdAt"][:10]
        created_year = int(created_str[:4])
        years = max(1, dt.date.today().year - created_year)

        cc = u["contributionsCollection"]
        data.update({
            "source": "github_graphql",
            "avatar_url": u.get("avatarUrl") or data["avatar_url"],
            "followers": u["followers"]["totalCount"],
            "following": u["following"]["totalCount"],
            "repos": u["repositories"]["totalCount"],
            "stars": stars,
            "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            "prs": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"],
            "contributed_to": u["repositoriesContributedTo"]["totalCount"],
            "years": years,
            "created_at": created_str,
            "total_contributions": cal["totalContributions"],
            "days": days,
            "languages": languages or data["languages"],
        })
    except Exception:
        pass
    return data


def fetch_achievements() -> list[dict[str, Any]]:
    """Scrape github.com/USERNAME?tab=achievements with fallback to known badges."""
    fallback = [
        {"slug": "pull-shark", "name": "Pull Shark", "tier": "x2", "desc": "Merged pull requests"},
        {"slug": "quickdraw", "name": "Quickdraw", "tier": "x1", "desc": "Closed issue/PR < 5m"},
        {"slug": "yolo", "name": "YOLO", "tier": "x1", "desc": "Merged PR without review"},
        {"slug": "pair-extraordinaire", "name": "Pair Extraordinaire", "tier": "x2", "desc": "Co-authored commits"},
        {"slug": "starstruck", "name": "Starstruck", "tier": "x1", "desc": "Repository stars earned"},
        {"slug": "arctic-vault", "name": "Galaxy Brain", "tier": "x1", "desc": "Accepted answers"},
    ]
    try:
        raw = _http_get(
            f"https://github.com/{USERNAME}?tab=achievements",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        ).decode("utf-8", errors="ignore")
        # Look for achievement slugs & tier badges in HTML
        matches = re.findall(
            r'achievement=([a-z0-9-]+).*?(?:achievement-tier-label[^>]*>\s*(x\d+)\s*<)?',
            raw,
            flags=re.S,
        )
        seen: dict[str, str] = {}
        for slug, tier in matches:
            if slug not in seen:
                seen[slug] = tier or "x1"
        if seen:
            out = []
            for slug, tier in list(seen.items())[:6]:
                pretty = slug.replace("-", " ").title()
                out.append({"slug": slug, "name": pretty, "tier": tier, "desc": "GitHub Achievement"})
            return out
    except Exception:
        pass
    return fallback


def fetch_coding_stats() -> dict[str, Any]:
    path = DATA_DIR / "coding_stats.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "leetcode": {"username": "Nandu_2007_", "solved": 271, "easy": 136, "medium": 102, "hard": 33, "streak": 28},
        "codechef": {"username": "nandu_2007", "rating": 980, "stars": 1, "solved": 257, "division": "Div 4"},
        "gfg": {"username": "nandu07", "score": 50, "solved": 34, "institute_rank": "#554"},
        "hackerrank": {"username": "nandu_2007", "total_solved": 57, "top_stars": 4},
    }


def fetch_avatar_and_tiles(avatar_url: str, size: int = 200) -> tuple[str, list[dict[str, Any]]]:
    """Fetch avatar (or build procedural fallback) and sample ~450 colour tiles."""
    img: Image.Image | None = None
    try:
        raw = _http_get(avatar_url, timeout=10)
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        pass

    if img is None:
        # Clean procedural fallback portrait so offline builds never break
        img = Image.new("RGB", (size, size), (22, 24, 28))
        dr = ImageDraw.Draw(img)
        for y in range(size):
            r = int(28 + (y / size) * 40)
            g = int(30 + (y / size) * 20)
            b = int(34 + (y / size) * 14)
            dr.line([(0, y), (size, y)], fill=(r, g, b))
        dr.ellipse((42, 34, 158, 150), fill=(255, 138, 61))
        dr.ellipse((56, 48, 144, 136), fill=(255, 212, 92))
        dr.pieslice((26, 130, 174, 230), 180, 360, fill=(143, 214, 148))

    img = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Sample ~450 circular tiles on a 24x24 grid inside the circle
    grid = 24
    cell = size / grid
    tiles: list[dict[str, Any]] = []
    cx = cy = size / 2.0
    rad = size / 2.0 - 2.0
    for gy in range(grid):
        for gx in range(grid):
            px = (gx + 0.5) * cell
            py = (gy + 0.5) * cell
            dist = math.hypot(px - cx, py - cy)
            if dist <= rad:
                r, g, b = img.getpixel((min(size - 1, int(px)), min(size - 1, int(py))))
                idx = len(tiles)
                angle = (idx * 137.508) % 360.0
                spread = 70.0 + (idx % 7) * 14.0
                dx = math.cos(math.radians(angle)) * spread
                dy = math.sin(math.radians(angle)) * spread
                rot = ((idx * 37) % 140) - 70
                tiles.append({
                    "x": gx * cell,
                    "y": gy * cell,
                    "w": cell + 0.5,
                    "h": cell + 0.5,
                    "color": f"#{r:02X}{g:02X}{b:02X}",
                    "dx": dx,
                    "dy": dy,
                    "r": rot,
                    "delay": (idx % 18) * 0.045,
                })
    return b64, tiles


# ---------------------------------------------------------------------------
# SVG Card Wrapper
# ---------------------------------------------------------------------------
def wrap_svg(
    w: int,
    h: int,
    body: str,
    tracker: CharTracker,
    label: str,
    css: str = "",
    defs: str = "",
    draw_frame: bool = True,
) -> str:
    """Wrap SVG body with subsetted fonts, reduced-motion rules, and charcoal frame."""
    fonts_css = build_font_faces(tracker.used)
    base_css = (
        "svg{shape-rendering:geometricPrecision}"
        "@media (prefers-reduced-motion: reduce){"
        "*{animation:none!important;transition:none!important}"
        ".anim-only{display:none!important}"
        ".static-show{opacity:1!important;transform:none!important}"
        "}"
    )
    if STATIC:
        css = ""
    full_css = fonts_css + base_css + css

    frame = ""
    if draw_frame:
        frame = (
            f'<rect x="0.75" y="0.75" width="{w - 1.5:.2f}" height="{h - 1.5:.2f}" '
            f'rx="{RADIUS}" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.5"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
        f'<title>{esc(label)}</title>'
        f'<defs>{defs}</defs>'
        f'<style>{full_css}</style>'
        f'{frame}{body}'
        f'</svg>'
    )


# ---------------------------------------------------------------------------
# Card 1: Header (1280 x 440)
# ---------------------------------------------------------------------------
def render_header(gh: dict[str, Any], avatar_b64: str, tiles: list[dict[str, Any]]) -> str:
    w, h = FULL_W, 440
    tr = CharTracker()
    cx, cy = 230, 220

    defs = f"""
    <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}"/>
      <stop offset="50%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="{SAGE}"/>
    </linearGradient>
    <linearGradient id="scanGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{BUTTER}" stop-opacity="0.75"/>
      <stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="avatarClip"><circle cx="{cx}" cy="{cy}" r="96"/></clipPath>
    """

    # 52 weekly contribution radial bars
    days = gh["days"]
    weeks_totals = []
    for i in range(0, min(len(days), 52 * 7), 7):
        chunk = days[i:i + 7]
        weeks_totals.append(sum(d["count"] for d in chunk))
    while len(weeks_totals) < 52:
        weeks_totals.insert(0, 0)
    max_wk = max(weeks_totals) or 1

    radial_bars = []
    for i, wt in enumerate(weeks_totals[:52]):
        ang = (i / 52.0) * 360.0 - 90.0
        rad_a = math.radians(ang)
        r0 = 128.0
        bar_len = 6.0 + (wt / max_wk) * 28.0
        r1 = r0 + bar_len
        x1, y1 = cx + r0 * math.cos(rad_a), cy + r0 * math.sin(rad_a)
        x2, y2 = cx + r1 * math.cos(rad_a), cy + r1 * math.sin(rad_a)
        lvl = 0 if wt == 0 else min(5, 1 + int((wt / max_wk) * 4.99))
        col = HEAT[lvl]
        radial_bars.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{col}" stroke-width="3.2" stroke-linecap="round"/>'
        )

    # 8 orbiting tech logos on dashed circle (r=178)
    orbit_slugs = ["rust", "cplusplus", "kotlin", "typescript", "react", "python", "docker", "android"]
    orbit_items = []
    for idx, slug in enumerate(orbit_slugs):
        ang = (idx / len(orbit_slugs)) * 2 * math.pi
        ox = cx + 178 * math.cos(ang)
        oy = cy + 178 * math.sin(ang)
        brand = adjust_brand_hex(ICONS.get(slug, {}).get("hex", "F3EEE6"), for_light_bg=False)
        orbit_items.append(
            f'<g transform="translate({ox:.1f},{oy:.1f})">'
            f'<g class="orbit-counter">'
            f'<circle r="15" fill="{BG_ELEVATED}" stroke="{BORDER_SOFT}" stroke-width="1.2"/>'
            f'{icon_svg(slug, -8.5, -8.5, 17, brand)}'
            f'</g></g>'
        )

    # ~450 colour tiles sampled from avatar
    ax0, ay0 = cx - 100, cy - 100
    tile_rects = []
    if not STATIC:
        for t in tiles:
            tx = ax0 + t["x"]
            ty = ay0 + t["y"]
            tile_rects.append(
                f'<rect class="tile" x="{tx:.1f}" y="{ty:.1f}" width="{t["w"]:.1f}" height="{t["h"]:.1f}" '
                f'fill="{t["color"]}" style="--dx:{t["dx"]:.1f}px;--dy:{t["dy"]:.1f}px;--r:{t["r"]}deg;'
                f'animation-delay:{t["delay"]:.2f}s"/>'
            )

    # Status bubble
    status_txt = tr.add("mono400", PROFILE_INFO["status"])
    sb_w = measure_text(status_txt, "mono400", 11) + 28
    sb_x, sb_y = cx + 48, cy + 72

    # Right side text
    rx = 450
    cmd_txt = tr.add("mono400", "~/github $ whoami")
    name_txt = tr.add("sans800", PROFILE_INFO["name"])

    roles = PROFILE_INFO["roles"]
    for r in roles:
        tr.add("mono400", r)

    loc_txt = tr.add("sans500", PROFILE_INFO["location"])
    col_txt = tr.add("sans500", PROFILE_INFO["college"])
    lrn_txt = tr.add("sans500", f"Learning: {PROFILE_INFO['learning']}")

    stats = [
        ("FOLLOWERS", str(gh["followers"]), TANGERINE),
        ("STARS", str(gh["stars"]), BUTTER),
        ("REPOS", str(gh["repos"]), SAGE),
        ("YEARLY CONTRIBS", f"{gh['total_contributions']:,}", BLUSH),
    ]
    stat_pills = []
    pill_w, pill_gap = 186, 15
    for idx, (lbl, val, acc) in enumerate(stats):
        px = rx + idx * (pill_w + pill_gap)
        py = 342
        tr.add("mono400", lbl)
        tr.add("sans700", val)
        stat_pills.append(
            f'<rect x="{px}" y="{py}" width="{pill_w}" height="64" rx="12" fill="{BG_ELEVATED}" stroke="{BORDER}"/>'
            f'<circle cx="{px + 18}" cy="{py + 21}" r="3.5" fill="{acc}"/>'
            f'<text x="{px + 28}" y="{py + 25}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(lbl)}</text>'
            f'<text x="{px + 18}" y="{py + 50}" font-family="{FONT_SANS}" font-weight="700" font-size="22" fill="{TEXT}">{esc(val)}</text>'
        )

    # Role typewriter animation (4 roles on 12s cycle)
    role_lines = []
    if STATIC:
        r0 = roles[0]
        rw = measure_text(r0, "mono400", 18)
        role_lines.append(
            f'<text x="{rx}" y="198" font-family="{FONT_MONO}" font-size="18" fill="{TANGERINE}">{esc(r0)}</text>'
            f'<rect x="{rx + rw + 6:.1f}" y="182" width="10" height="20" rx="2" fill="{TANGERINE}"/>'
        )
    else:
        for idx, r in enumerate(roles):
            rw = measure_text(r, "mono400", 18)
            role_lines.append(
                f'<g class="role-item role-{idx}">'
                f'<text x="{rx}" y="198" font-family="{FONT_MONO}" font-size="18" fill="{TANGERINE}">{esc(r)}</text>'
                f'<rect class="cursor" x="{rx + rw + 6:.1f}" y="182" width="10" height="20" rx="2" fill="{TANGERINE}"/>'
                f'</g>'
            )

    css = f"""
    .spin-ring{{transform-origin:{cx}px {cy}px;animation:spin 18s linear infinite}}
    .orbit-ring{{transform-origin:{cx}px {cy}px;animation:spin 42s linear infinite}}
    .orbit-counter{{transform-box:fill-box;transform-origin:center;animation:spinRev 42s linear infinite}}
    @keyframes spin{{from{{transform:rotate(0deg)}}to{{transform:rotate(360deg)}}}}
    @keyframes spinRev{{from{{transform:rotate(0deg)}}to{{transform:rotate(-360deg)}}}}
    .tile{{transform-box:fill-box;transform-origin:center;animation:tileCycle 14s cubic-bezier(.22,1,.36,1) infinite}}
    @keyframes tileCycle{{
      0%{{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.5)}}
      18%{{opacity:1;transform:translate(0,0) rotate(0deg) scale(1)}}
      32%{{opacity:1;transform:translate(0,0) rotate(0deg) scale(1)}}
      42%{{opacity:0;transform:translate(0,0) rotate(0deg) scale(1)}}
      82%{{opacity:0;transform:translate(0,0) rotate(0deg) scale(1)}}
      92%{{opacity:1;transform:translate(calc(var(--dx)*.8),calc(var(--dy)*.8)) rotate(var(--r)) scale(.6)}}
      100%{{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.5)}}
    }}
    .photo-fade{{animation:photoCycle 14s ease-in-out infinite}}
    @keyframes photoCycle{{
      0%,26%{{opacity:0}}
      38%,80%{{opacity:1}}
      90%,100%{{opacity:0}}
    }}
    .scan-bar{{animation:scanMove 14s ease-in-out infinite}}
    @keyframes scanMove{{
      0%,38%{{transform:translateY(-110px);opacity:0}}
      42%{{opacity:1}}
      58%{{transform:translateY(110px);opacity:1}}
      62%,100%{{transform:translateY(120px);opacity:0}}
    }}
    .role-item{{opacity:0}}
    .role-0{{animation:role0 12s steps(1,end) infinite}}
    .role-1{{animation:role1 12s steps(1,end) infinite}}
    .role-2{{animation:role2 12s steps(1,end) infinite}}
    .role-3{{animation:role3 12s steps(1,end) infinite}}
    @keyframes role0{{0%,24%{{opacity:1}}25%,100%{{opacity:0}}}}
    @keyframes role1{{0%,24%{{opacity:0}}25%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
    @keyframes role2{{0%,49%{{opacity:0}}50%,74%{{opacity:1}}75%,100%{{opacity:0}}}}
    @keyframes role3{{0%,74%{{opacity:0}}75%,99%{{opacity:1}}100%{{opacity:0}}}}
    .cursor{{animation:blink 0.9s steps(2,start) infinite}}
    @keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
    .pulse-dot{{animation:pulseDot 2s ease-in-out infinite}}
    @keyframes pulseDot{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}
    """

    photo_cls = ' class="photo-fade"' if not STATIC else ""
    scan_el = (
        f'<rect class="scan-bar anim-only" x="{cx - 100}" y="{cy - 20}" width="200" height="36" fill="url(#scanGrad)"/>'
        if not STATIC else ""
    )

    body = f"""
    {''.join(radial_bars)}
    <circle cx="{cx}" cy="{cy}" r="178" fill="none" stroke="{BORDER_SOFT}" stroke-width="1.2" stroke-dasharray="4 6"/>
    <g class="orbit-ring">{''.join(orbit_items)}</g>
    <circle class="spin-ring" cx="{cx}" cy="{cy}" r="108" fill="none" stroke="url(#ringGrad)" stroke-width="3.5" stroke-dasharray="220 45 80 35"/>
    <circle cx="{cx}" cy="{cy}" r="98" fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="1.5"/>
    <g clip-path="url(#avatarClip)">
      <image{photo_cls} x="{ax0}" y="{ay0}" width="200" height="200" href="data:image/png;base64,{avatar_b64}"/>
      {''.join(tile_rects)}
      {scan_el}
    </g>
    <g>
      <rect x="{sb_x}" y="{sb_y}" width="{sb_w:.1f}" height="24" rx="12" fill="{BG_ELEVATED}" stroke="{BORDER_SOFT}"/>
      <circle class="pulse-dot" cx="{sb_x + 12}" cy="{sb_y + 12}" r="4" fill="{SAGE}"/>
      <text x="{sb_x + 22}" y="{sb_y + 16}" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(status_txt)}</text>
    </g>

    <text x="{rx}" y="76" font-family="{FONT_MONO}" font-size="15" fill="{MUTED}">{esc(cmd_txt)}</text>
    <text x="{rx}" y="152" font-family="{FONT_SANS}" font-weight="800" font-size="70" letter-spacing="-1.5" fill="{TEXT}">{esc(name_txt)}</text>
    {''.join(role_lines)}

    <g transform="translate({rx}, 233)">
      <path d="M8 1a5 5 0 0 0-5 5c0 3.7 5 9 5 9s5-5.3 5-9a5 5 0 0 0-5-5zm0 6.8A1.8 1.8 0 1 1 8 4.2a1.8 1.8 0 0 1 0 3.6z" fill="{TANGERINE}"/>
      <text x="24" y="13" font-family="{FONT_SANS}" font-weight="500" font-size="15" fill="{MUTED}">{esc(loc_txt)}</text>
    </g>
    <g transform="translate({rx}, 263)">
      <path d="M8 2L1 5.5 8 9l7-3.5L8 2zm-4.5 5v3.5c0 1.4 2 2.5 4.5 2.5s4.5-1.1 4.5-2.5V7L8 9.2 3.5 7z" fill="{BUTTER}"/>
      <text x="24" y="13" font-family="{FONT_SANS}" font-weight="500" font-size="15" fill="{MUTED}">{esc(col_txt)}</text>
    </g>
    <g transform="translate({rx}, 293)">
      <path d="M8 1.5l1.9 4.1 4.5.6-3.3 3.1.8 4.5L8 11.7l-3.9 2.1.8-4.5-3.3-3.1 4.5-.6L8 1.5z" fill="{SAGE}"/>
      <text x="24" y="13" font-family="{FONT_SANS}" font-weight="500" font-size="15" fill="{MUTED}">{esc(lrn_txt)}</text>
    </g>

    {''.join(stat_pills)}
    """
    return wrap_svg(w, h, body, tr, f"{PROFILE_INFO['name']} GitHub Profile Header", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 2: About as a Chat App (1280 x 560)
# ---------------------------------------------------------------------------
def render_about(avatar_b64: str) -> str:
    w, h = FULL_W, 560
    tr = CharTracker()

    defs = '<clipPath id="miniAv"><circle cx="48" cy="42" r="18"/></clipPath>'
    header_name = tr.add("sans700", PROFILE_INFO["name"])
    header_sub = tr.add("mono400", "online · usually replies in a commit")

    messages = [
        ("q", "What are you building right now?"),
        ("a", "Harmonix — a native Android music player with a sub-4.2ms Rust & C++ DSP engine."),
        ("q", "What's your core stack?"),
        ("a", "Rust, C++, Kotlin, TypeScript & Python. Systems code to sleek product UIs."),
        ("q", "Where are you studying?"),
        ("a", "B.Tech IT at Aditya College of Engineering (2024–2028), Kakinada."),
        ("q", "What drives your engineering?"),
        ("a", "Local-first speed, zero-bloat architecture, and measurable craft."),
    ]

    bubbles = []
    y_cursor = 104
    row_step = 54
    for idx, (side, text) in enumerate(messages):
        tr.add("sans500", text)
        tw = measure_text(text, "sans500", 14.5)
        bw = min(760.0, tw + 34.0)
        bh = 38
        is_q = side == "q"
        bx = 34 if is_q else (w - 34 - bw)
        fill = BG_MUTED if is_q else TANGERINE
        tfill = TEXT if is_q else DARK_TEXT
        tx = bx + 17

        t_start = idx * 2.3
        dot_x = bx + 18

        if STATIC:
            bubbles.append(
                f'<rect x="{bx:.1f}" y="{y_cursor}" width="{bw:.1f}" height="{bh}" rx="14" fill="{fill}"/>'
                f'<text x="{tx:.1f}" y="{y_cursor + 24}" font-family="{FONT_SANS}" font-weight="500" font-size="14.5" fill="{tfill}">{esc(text)}</text>'
            )
        else:
            bubbles.append(
                f'<g class="typing t-{idx}" style="animation-delay:{t_start:.2f}s">'
                f'<rect x="{bx:.1f}" y="{y_cursor + 4}" width="54" height="30" rx="15" fill="{BG_ELEVATED}" stroke="{BORDER_SOFT}"/>'
                f'<circle class="tdot d1" cx="{dot_x:.1f}" cy="{y_cursor + 19}" r="3.2" fill="{MUTED}"/>'
                f'<circle class="tdot d2" cx="{dot_x + 10:.1f}" cy="{y_cursor + 19}" r="3.2" fill="{MUTED}"/>'
                f'<circle class="tdot d3" cx="{dot_x + 20:.1f}" cy="{y_cursor + 19}" r="3.2" fill="{MUTED}"/>'
                f'</g>'
                f'<g class="msg m-{idx}" style="animation-delay:{t_start + 0.85:.2f}s">'
                f'<rect x="{bx:.1f}" y="{y_cursor}" width="{bw:.1f}" height="{bh}" rx="14" fill="{fill}"/>'
                f'<text x="{tx:.1f}" y="{y_cursor + 24}" font-family="{FONT_SANS}" font-weight="500" font-size="14.5" fill="{tfill}">{esc(text)}</text>'
                f'</g>'
            )
        y_cursor += row_step

    css = """
    .typing{opacity:0;animation:typingShow 22s ease-in-out infinite}
    @keyframes typingShow{
      0%{opacity:0}
      1%{opacity:1}
      4.2%{opacity:1}
      4.5%,100%{opacity:0}
    }
    .msg{opacity:0;animation:msgPop 22s cubic-bezier(.22,1,.36,1) infinite}
    @keyframes msgPop{
      0%{opacity:0;transform:translateY(8px)}
      2%{opacity:1;transform:translateY(0)}
      88%{opacity:1;transform:translateY(0)}
      95%,100%{opacity:0;transform:translateY(-4px)}
    }
    .tdot{animation:bounceDot .7s ease-in-out infinite}
    .d2{animation-delay:.14s}
    .d3{animation-delay:.28s}
    @keyframes bounceDot{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}
    """

    body = f"""
    <rect x="1.5" y="1.5" width="{w - 3}" height="82" rx="16" fill="{BG_ELEVATED}"/>
    <line x1="1" y1="84" x2="{w - 1}" y2="84" stroke="{BORDER}" stroke-width="1.2"/>
    <g clip-path="url(#miniAv)">
      <image x="30" y="24" width="36" height="36" href="data:image/png;base64,{avatar_b64}"/>
    </g>
    <circle cx="61" cy="55" r="5.5" fill="{SAGE}" stroke="{BG_ELEVATED}" stroke-width="2"/>
    <text x="80" y="39" font-family="{FONT_SANS}" font-weight="700" font-size="18" fill="{TEXT}">{esc(header_name)}</text>
    <text x="80" y="59" font-family="{FONT_MONO}" font-size="12" fill="{SAGE}">{esc(header_sub)}</text>
    {''.join(bubbles)}
    """
    return wrap_svg(w, h, body, tr, "About Nandi Vardhan — Chat", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 3: Tech Stack — 36 tools on 3 tilted 3D rings (1280 x 430)
# ---------------------------------------------------------------------------
def render_stack() -> str:
    w, h = FULL_W, 430
    tr = CharTracker()

    title = tr.add("mono400", "TECH STACK // 36 TOOLS IN ORBIT")
    defs_list = [
        f"""
        <radialGradient id="creamBall" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#FFFFFF"/>
          <stop offset="55%" stop-color="#ECE4D8"/>
          <stop offset="100%" stop-color="#B7AD9E"/>
        </radialGradient>
        <filter id="ballShadow" x="-30%" y="-30%" width="160%" height="160%">
          <feDropShadow dx="0" dy="6" stdDeviation="4" flood-color="#000000" flood-opacity="0.55"/>
        </filter>
        """
    ]

    rings_svg = []
    centers = [228, 640, 1052]
    cy = 242
    rx, ry = 162.0, 62.0

    for r_idx, ring in enumerate(TECH_RINGS):
        cx = centers[r_idx]
        r_title = tr.add("mono400", ring["title"])
        r_col = ring["color"]
        dur = ring["duration"]
        direction = ring["direction"]
        items = ring["items"]
        n = len(items)

        # Title above ring
        tw = measure_text(r_title, "mono400", 12)
        rings_svg.append(
            f'<text x="{cx - tw / 2:.1f}" y="86" font-family="{FONT_MONO}" font-size="12" fill="{r_col}">{esc(r_title)}</text>'
        )

        # Build SMIL orbit values (25 keyframes around ellipse)
        steps = 24
        trans_vals = []
        scale_vals = []
        op_back_vals = []
        op_front_vals = []
        for s in range(steps + 1):
            theta = (s / steps) * 2 * math.pi * direction
            px = cx + rx * math.cos(theta)
            py = cy + ry * math.sin(theta)
            sin_t = math.sin(theta)
            depth = (sin_t + 1.0) * 0.5  # 0 at back, 1 at front
            sc = 0.68 + 0.44 * depth
            op = 0.42 + 0.58 * depth
            trans_vals.append(f"{px:.1f},{py:.1f}")
            scale_vals.append(f"{sc:.2f}")
            op_back_vals.append(f"{op:.2f}" if sin_t < 0 else "0")
            op_front_vals.append(f"{op:.2f}" if sin_t >= 0 else "0")

        trans_str = ";".join(trans_vals)
        scale_str = ";".join(scale_vals)
        op_back_str = ";".join(op_back_vals)
        op_front_str = ";".join(op_front_vals)

        def make_balls(is_front: bool) -> str:
            out = []
            op_str = op_front_str if is_front else op_back_str
            for i, slug in enumerate(items):
                info = ICONS.get(slug, {"hex": "141311", "path": ""})
                brand = adjust_brand_hex(info["hex"], for_light_bg=True)
                if STATIC:
                    theta = (i / n) * 2 * math.pi
                    sin_t = math.sin(theta)
                    if (is_front and sin_t < 0) or (not is_front and sin_t >= 0):
                        continue
                    px = cx + rx * math.cos(theta)
                    py = cy + ry * sin_t
                    depth = (sin_t + 1.0) * 0.5
                    sc = 0.68 + 0.44 * depth
                    op = 0.42 + 0.58 * depth
                    out.append(
                        f'<g transform="translate({px:.1f},{py:.1f}) scale({sc:.2f})" opacity="{op:.2f}">'
                        f'<circle r="20" fill="url(#creamBall)" filter="url(#ballShadow)"/>'
                        f'<ellipse cx="-6" cy="-7" rx="6" ry="3.5" fill="#FFFFFF" opacity="0.65" transform="rotate(-28 -6 -7)"/>'
                        f'{icon_svg(slug, -10.5, -10.5, 21, brand)}'
                        f'</g>'
                    )
                else:
                    begin = f"-{(i / n) * dur:.2f}s"
                    out.append(
                        f'<g>'
                        f'<animateTransform attributeName="transform" type="translate" values="{trans_str}" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
                        f'<g>'
                        f'<animateTransform attributeName="transform" type="scale" values="{scale_str}" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
                        f'<animate attributeName="opacity" values="{op_str}" calcMode="discrete" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
                        f'<circle r="20" fill="url(#creamBall)" filter="url(#ballShadow)"/>'
                        f'<ellipse cx="-6" cy="-7" rx="6" ry="3.5" fill="#FFFFFF" opacity="0.65" transform="rotate(-28 -6 -7)"/>'
                        f'{icon_svg(slug, -10.5, -10.5, 21, brand)}'
                        f'</g></g>'
                    )
            return "".join(out)

        rings_svg.append(
            f'<g>{make_balls(False)}</g>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx:.0f}" ry="{ry:.0f}" fill="none" stroke="{r_col}" stroke-opacity="0.32" stroke-width="1.5" stroke-dasharray="6 5"/>'
            f'<g>{make_balls(True)}</g>'
        )

    body = f"""
    <text x="34" y="42" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="34" y1="56" x2="{w - 34}" y2="56" stroke="{BORDER}" stroke-width="1"/>
    {''.join(rings_svg)}
    """
    return wrap_svg(w, h, body, tr, "Tech Stack — 36 Tools on 3D Orbit Rings", defs="".join(defs_list))


# ---------------------------------------------------------------------------
# Card 4a: GitHub Stats Isometric 3D Bars + Gold Rank Coin (630 x 340)
# ---------------------------------------------------------------------------
def render_stats(gh: dict[str, Any]) -> str:
    w, h = HALF_W, 340
    tr = CharTracker()
    title = tr.add("mono400", "GITHUB STATS // ISOMETRIC")

    metrics = [
        ("COMMITS", gh["commits"], TANGERINE),
        ("PRS", gh["prs"], BUTTER),
        ("ISSUES", gh["issues"], SAGE),
        ("STARS", gh["stars"], BLUSH),
        ("REPOS", gh["repos"], TANGERINE),
        ("FOLLOWERS", gh["followers"], BUTTER),
    ]

    score = gh["commits"] * 0.5 + gh["prs"] * 12 + gh["stars"] * 15 + gh["followers"] * 6
    if score >= 2500:
        rank = "S"
    elif score >= 1400:
        rank = "A+"
    elif score >= 800:
        rank = "A"
    elif score >= 450:
        rank = "A-"
    elif score >= 200:
        rank = "B+"
    else:
        rank = "B"
    tr.add("sans800", rank)
    rank_lbl = tr.add("mono400", "GRADE")

    defs = f"""
    <linearGradient id="coinGold" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFF2B2"/>
      <stop offset="45%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="#C88719"/>
    </linearGradient>
    """

    max_log = max(math.log10(max(1, v) + 1) for _, v, _ in metrics) or 1.0
    floor_y = 268.0
    bars_svg = []
    for i, (lbl, val, col) in enumerate(metrics):
        bx = 44.0 + i * 62.0
        bh = 24.0 + (math.log10(max(1, val) + 1) / max_log) * 140.0
        by = floor_y - bh
        tr.add("mono400", lbl)
        val_s = str(val)
        tr.add("sans700", val_s)

        # Isometric 3D bar (front, right side, top diamond)
        bw, dx, dy = 26.0, 12.0, -7.0
        bar_grp = (
            f'<polygon points="{bx},{by} {bx+bw},{by} {bx+bw},{floor_y} {bx},{floor_y}" fill="{col}"/>'
            f'<polygon points="{bx+bw},{by} {bx+bw+dx},{by+dy} {bx+bw+dx},{floor_y+dy} {bx+bw},{floor_y}" fill="{col}" fill-opacity="0.65"/>'
            f'<polygon points="{bx},{by} {bx+dx},{by+dy} {bx+bw+dx},{by+dy} {bx+bw},{by}" fill="#FFFFFF" fill-opacity="0.28"/>'
        )
        if not STATIC:
            bar_grp = (
                f'<g class="bar-grow" style="transform-origin:{bx + bw/2:.1f}px {floor_y}px;animation-delay:{i*0.12:.2f}s">'
                f'{bar_grp}</g>'
            )
        vw = measure_text(val_s, "sans700", 14)
        lw = measure_text(lbl, "mono400", 9.5)
        bars_svg.append(
            f'{bar_grp}'
            f'<text class="val-pop" style="animation-delay:{0.4 + i*0.12:.2f}s" x="{bx + bw/2 + 4 - vw/2:.1f}" y="{by - 12:.1f}" '
            f'font-family="{FONT_SANS}" font-weight="700" font-size="14" fill="{TEXT}">{esc(val_s)}</text>'
            f'<text x="{bx + bw/2 - lw/2:.1f}" y="{floor_y + 24:.1f}" font-family="{FONT_MONO}" font-size="9.5" fill="{MUTED}">{esc(lbl)}</text>'
        )

    coin_cx, coin_cy = 516, 178
    css = """
    .bar-grow{animation:barUp .9s cubic-bezier(.16,1,.36,1) both}
    @keyframes barUp{from{transform:scaleY(0.04)}to{transform:scaleY(1)}}
    .val-pop{animation:popIn .6s ease-out both}
    @keyframes popIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
    .coin-flip{transform-box:fill-box;transform-origin:center;animation:coinFlip 6s ease-in-out infinite}
    @keyframes coinFlip{0%,72%{transform:scaleX(1)}82%{transform:scaleX(0.08)}92%,100%{transform:scaleX(1)}}
    """

    coin_cls = ' class="coin-flip"' if not STATIC else ""
    rw = measure_text(rank, "sans800", 46)
    glw = measure_text(rank_lbl, "mono400", 11)

    body = f"""
    <text x="28" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="28" y1="52" x2="{w - 28}" y2="52" stroke="{BORDER}" stroke-width="1"/>
    <line x1="32" y1="{floor_y}" x2="412" y2="{floor_y}" stroke="{BORDER_SOFT}" stroke-width="1.2"/>
    {''.join(bars_svg)}
    <g{coin_cls}>
      <circle cx="{coin_cx + 4}" cy="{coin_cy + 5}" r="62" fill="#7D520A"/>
      <circle cx="{coin_cx}" cy="{coin_cy}" r="62" fill="url(#coinGold)" stroke="#FFF5C8" stroke-width="2"/>
      <circle cx="{coin_cx}" cy="{coin_cy}" r="52" fill="none" stroke="#8A5A0C" stroke-width="1.5" stroke-dasharray="4 3"/>
      <text x="{coin_cx - rw / 2:.1f}" y="{coin_cy + 16}" font-family="{FONT_SANS}" font-weight="800" font-size="46" fill="{DARK_TEXT}">{esc(rank)}</text>
    </g>
    <text x="{coin_cx - glw / 2:.1f}" y="{coin_cy + 90}" font-family="{FONT_MONO}" font-size="11" fill="{BUTTER}">{esc(rank_lbl)}</text>
    """
    return wrap_svg(w, h, body, tr, "GitHub Stats", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 4b: Most Used Languages — Tilted 3D Donut (630 x 340)
# ---------------------------------------------------------------------------
def render_languages(gh: dict[str, Any]) -> str:
    w, h = HALF_W, 340
    tr = CharTracker()
    title = tr.add("mono400", "MOST USED LANGUAGES // 3D")

    langs = gh["languages"]
    total_b = sum(l["bytes"] for l in langs) or 1
    cx, cy = 186.0, 184.0
    rx, ry = 112.0, 62.0
    irx, iry = 58.0, 32.0
    depth = 26.0

    slices_svg = []
    legend_svg = []
    angle = -math.pi / 2

    for idx, lang in enumerate(langs):
        frac = lang["bytes"] / total_b
        sweep = frac * 2 * math.pi
        a0, a1 = angle, angle + sweep
        angle = a1

        x0, y0 = cx + rx * math.cos(a0), cy + ry * math.sin(a0)
        x1, y1 = cx + rx * math.cos(a1), cy + ry * math.sin(a1)
        ix0, iy0 = cx + irx * math.cos(a0), cy + iry * math.sin(a0)
        ix1, iy1 = cx + irx * math.cos(a1), cy + iry * math.sin(a1)
        large = 1 if sweep > math.pi else 0
        col = lang["color"]

        top_path = (
            f"M {x0:.2f} {y0:.2f} A {rx} {ry} 0 {large} 1 {x1:.2f} {y1:.2f} "
            f"L {ix1:.2f} {iy1:.2f} A {irx} {iry} 0 {large} 0 {ix0:.2f} {iy0:.2f} Z"
        )
        # Extruded outer wall ONLY for the front-facing arc (sin(a) >= 0, i.e., a in [0, pi])
        fa0 = max(0.0, a0)
        fa1 = min(math.pi, a1)
        wall_svg = ""
        if fa1 > fa0 + 0.01:
            wx0, wy0 = cx + rx * math.cos(fa0), cy + ry * math.sin(fa0)
            wx1, wy1 = cx + rx * math.cos(fa1), cy + ry * math.sin(fa1)
            flarge = 1 if (fa1 - fa0) > math.pi else 0
            wall_path = (
                f"M {wx0:.2f} {wy0:.2f} A {rx} {ry} 0 {flarge} 1 {wx1:.2f} {wy1:.2f} "
                f"L {wx1:.2f} {wy1 + depth:.2f} A {rx} {ry} 0 {flarge} 0 {wx0:.2f} {wy0 + depth:.2f} Z"
            )
            wall_svg = f'<path d="{wall_path}" fill="{col}" fill-opacity="0.58"/>'

        cls = ' class="top-lift"' if (idx == 0 and not STATIC) else (' class="slice-drop"' if not STATIC else "")
        delay = f' style="animation-delay:{idx * 0.12:.2f}s"' if not STATIC else ""
        slices_svg.append(
            f'<g{cls}{delay}>'
            f'{wall_svg}'
            f'<path d="{top_path}" fill="{col}" stroke="{BG_CARD}" stroke-width="1.5"/>'
            f'</g>'
        )

        pct = f"{frac * 100:.1f}%"
        name = lang["name"]
        tr.add("sans700", name)
        tr.add("mono400", pct)
        ly = 104 + idx * 42
        legend_svg.append(
            f'<rect x="342" y="{ly - 12}" width="12" height="12" rx="3" fill="{col}"/>'
            f'<text x="364" y="{ly - 1}" font-family="{FONT_SANS}" font-weight="700" font-size="15" fill="{TEXT}">{esc(name)}</text>'
            f'<text x="596" y="{ly - 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(pct)}</text>'
            f'<rect x="364" y="{ly + 8}" width="232" height="4" rx="2" fill="{BG_MUTED}"/>'
            f'<rect x="364" y="{ly + 8}" width="{232 * frac:.1f}" height="4" rx="2" fill="{col}"/>'
        )

    css = """
    .slice-drop{animation:dropIn .7s cubic-bezier(.16,1,.36,1) both}
    @keyframes dropIn{from{opacity:0;transform:translateY(-20px)}to{opacity:1;transform:none}}
    .top-lift{animation:topLift 5s ease-in-out infinite}
    @keyframes topLift{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-10px)}}
    """

    body = f"""
    <text x="28" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="28" y1="52" x2="{w - 28}" y2="52" stroke="{BORDER}" stroke-width="1"/>
    {''.join(slices_svg)}
    {''.join(legend_svg)}
    """
    return wrap_svg(w, h, body, tr, "Most Used Languages", css=css)


# ---------------------------------------------------------------------------
# Card 4c: Activity Terrain — 3D Isometric Column Terrain (1280 x 440)
# ---------------------------------------------------------------------------
def _shade_hex(hex_str: str, factor: float) -> str:
    h = hex_str.lstrip("#")
    r = min(255, max(0, int(int(h[0:2], 16) * factor)))
    g = min(255, max(0, int(int(h[2:4], 16) * factor)))
    b = min(255, max(0, int(int(h[4:6], 16) * factor)))
    return f"#{r:02X}{g:02X}{b:02X}"


def render_terrain(gh: dict[str, Any]) -> str:
    w, h = FULL_W, 440
    tr = CharTracker()
    title = tr.add("mono400", "ACTIVITY TERRAIN // 26 WEEKS 3D")

    days182 = gh["days"][-182:]
    if not days182:
        days182 = [{"date": dt.date.today().isoformat(), "count": 0, "level": 0}] * 182

    total_26w = sum(d["count"] for d in days182)
    weeks = max(1, (len(days182) + 6) // 7)
    readout = tr.add("sans700", f"{total_26w:,} contributions in the last {weeks} weeks")
    pill_flat = tr.add("mono400", "Flat")
    pill_terr = tr.add("mono400", "Terrain")

    max_c = max(1, max(d["count"] for d in days182))
    yaw = math.radians(18.0)
    pitch = math.radians(56.0)
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    cos_p, sin_p = math.cos(pitch), math.sin(pitch)

    scale = 34.0
    cx0, cy0 = w * 0.50, 266.0
    half = 0.40  # leaves 0.20 gap between columns
    max_h_units = 3.6

    def proj(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float, float]:
        rx = gx * cos_y - gy * sin_y
        ry = gx * sin_y + gy * cos_y
        sx = cx0 + rx * scale
        sy = cy0 + ry * cos_p * scale - gz * sin_p * scale
        return sx, sy, ry

    # Build cells centered around (cols/2, 3)
    cols_count = (len(days182) + 6) // 7
    cells = []
    for i, d in enumerate(days182):
        col = i // 7
        row = i % 7
        gx = col - (cols_count - 1) / 2.0
        gy = row - 3.0
        norm = d["count"] / max_c
        hz = 0.08 + (norm ** 0.85) * max_h_units
        lvl = 0 if d["count"] == 0 else min(5, 1 + int(norm * 4.99))
        _, _, depth_ry = proj(gx, gy, 0.0)
        cells.append((depth_ry, col, row, gx, gy, hz, HEAT[lvl]))

    # Painter's algorithm: back-to-front by rotated Y
    cells.sort(key=lambda c: c[0])

    cols_svg = []
    for _, col, row, gx, gy, hz, base_col in cells:
        # 4 corners of cell footprint
        b0 = proj(gx - half, gy - half, 0.0)
        b1 = proj(gx + half, gy - half, 0.0)
        b2 = proj(gx + half, gy + half, 0.0)
        b3 = proj(gx - half, gy + half, 0.0)

        t0 = proj(gx - half, gy - half, hz)
        t1 = proj(gx + half, gy - half, hz)
        t2 = proj(gx + half, gy + half, hz)
        t3 = proj(gx - half, gy + half, hz)

        top_col = base_col
        front_col = _shade_hex(base_col, 0.72)
        side_col = _shade_hex(base_col, 0.50)

        # Front face (gy + half: b3->b2->t2->t3) & Right/Left visible face (gx - half for +18deg yaw: b0->b3->t3->t0)
        top_pts = f"{t0[0]:.1f},{t0[1]:.1f} {t1[0]:.1f},{t1[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {t3[0]:.1f},{t3[1]:.1f}"
        f_pts = f"{b3[0]:.1f},{b3[1]:.1f} {b2[0]:.1f},{b2[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {t3[0]:.1f},{t3[1]:.1f}"
        s_pts = f"{b0[0]:.1f},{b0[1]:.1f} {b3[0]:.1f},{b3[1]:.1f} {t3[0]:.1f},{t3[1]:.1f} {t0[0]:.1f},{t0[1]:.1f}"

        poly_grp = (
            f'<polygon points="{s_pts}" fill="{side_col}"/>'
            f'<polygon points="{f_pts}" fill="{front_col}"/>'
            f'<polygon points="{top_pts}" fill="{top_col}" stroke="{BG_CARD}" stroke-opacity="0.35" stroke-width="0.6"/>'
        )
        if not STATIC:
            delay = (col * 0.032) + (row * 0.018)
            dy_rise = max(6.0, (b2[1] - t2[1]))
            cols_svg.append(
                f'<g class="ter-col" style="--dy:{dy_rise:.1f}px;animation-delay:{delay:.2f}s">{poly_grp}</g>'
            )
        else:
            cols_svg.append(poly_grp)

    # Row labels (Mon, Wed, Fri) on the left edge
    row_labels = []
    for r_idx, lbl in [(0, "Mon"), (2, "Wed"), (4, "Fri")]:
        tr.add("mono400", lbl)
        lx, ly, _ = proj(-(cols_count - 1) / 2.0 - 1.35, r_idx - 3.0, 0.0)
        row_labels.append(
            f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(lbl)}</text>'
        )

    # Legend at bottom right
    less_txt = tr.add("mono400", "Less")
    more_txt = tr.add("mono400", "More")
    leg_x, leg_y = w - 224, h - 24
    leg_boxes = "".join(
        f'<rect x="{leg_x + 36 + i * 20}" y="{leg_y - 11}" width="14" height="14" rx="3" fill="{c}"/>'
        for i, c in enumerate(HEAT[:5])
    )

    css = """
    .ter-col{animation:terRise .85s cubic-bezier(.22,1.35,.36,1) both}
    @keyframes terRise{from{opacity:0;transform:translateY(var(--dy))}to{opacity:1;transform:none}}
    """

    body = f"""
    <text x="34" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <text x="34" y="64" font-family="{FONT_SANS}" font-weight="700" font-size="18" fill="{TEXT}">{esc(readout)}</text>

    <rect x="{w - 178}" y="26" width="144" height="30" rx="15" fill="{BG_ELEVATED}" stroke="{BORDER_SOFT}"/>
    <text x="{w - 142}" y="45" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(pill_flat)}</text>
    <rect x="{w - 108}" y="29" width="71" height="24" rx="12" fill="{TANGERINE}"/>
    <text x="{w - 72.5:.1f}" y="45" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" fill="{DARK_TEXT}">{esc(pill_terr)}</text>

    {''.join(row_labels)}
    {''.join(cols_svg)}

    <text x="{leg_x}" y="{leg_y}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(less_txt)}</text>
    {leg_boxes}
    <text x="{leg_x + 142}" y="{leg_y}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(more_txt)}</text>
    """
    return wrap_svg(w, h, body, tr, "GitHub Activity Terrain 3D", css=css)


# ---------------------------------------------------------------------------
# Card 5: Streak Card (1280 x 230)
# ---------------------------------------------------------------------------
def _compute_streaks(days: list[dict[str, Any]]) -> tuple[int, str, str, int, str, str]:
    cur_len, cur_s, cur_e = 0, "", ""
    best_len, best_s, best_e = 0, "", ""
    run = 0
    run_s = ""
    for d in days:
        if d["count"] > 0:
            if run == 0:
                run_s = d["date"]
            run += 1
            if run >= best_len:
                best_len, best_s, best_e = run, run_s, d["date"]
        else:
            run = 0
    # Current streak from end (allow today == 0 if yesterday > 0)
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        cur_len += 1
        cur_s = days[idx]["date"]
        if not cur_e:
            cur_e = days[idx]["date"]
        idx -= 1
    return cur_len, cur_s or "—", cur_e or "—", best_len, best_s or "—", best_e or "—"


def render_streak(gh: dict[str, Any]) -> str:
    w, h = FULL_W, 230
    tr = CharTracker()
    days = gh["days"]
    cur_len, cur_s, cur_e, best_len, best_s, best_e = _compute_streaks(days)
    total_s = f"{gh['total_contributions']:,}"
    start_d = days[0]["date"] if days else "—"
    end_d = days[-1]["date"] if days else "—"

    items = [
        ("TOTAL CONTRIBUTIONS", total_s, f"{start_d} → {end_d}", TANGERINE, False),
        ("CURRENT STREAK", f"{cur_len} days", f"{cur_s} → {cur_e}", BUTTER, True),
        ("LONGEST STREAK", f"{best_len} days", f"{best_s} → {best_e}", SAGE, False),
    ]

    cols = []
    col_w = w / 3.0
    for i, (lbl, val, rng, col, is_flame) in enumerate(items):
        cx = col_w * i + col_w / 2.0
        tr.add("mono400", lbl)
        tr.add("sans800", val)
        tr.add("mono400", rng)
        lw = measure_text(lbl, "mono400", 12)
        vw = measure_text(val, "sans800", 40)
        rw = measure_text(rng, "mono400", 12)

        if i > 0:
            cols.append(f'<line x1="{col_w * i:.1f}" y1="32" x2="{col_w * i:.1f}" y2="{h - 32}" stroke="{BORDER}" stroke-width="1.2"/>')

        if is_flame:
            ring_r = 46
            circ = 2 * math.pi * ring_r
            pct = min(1.0, cur_len / max(1, best_len))
            dash = circ * pct
            cols.append(
                f'<circle cx="{cx:.1f}" cy="92" r="{ring_r}" fill="none" stroke="{BG_MUTED}" stroke-width="6"/>'
                f'<circle cx="{cx:.1f}" cy="92" r="{ring_r}" fill="none" stroke="{TANGERINE}" stroke-width="6" '
                f'stroke-dasharray="{dash:.1f} {circ:.1f}" stroke-linecap="round" transform="rotate(-90 {cx:.1f} 92)"/>'
                f'<path class="flame" d="M{cx:.1f} 64 C{cx+14:.1f} 78 {cx+16:.1f} 96 {cx:.1f} 108 C{cx-16:.1f} 96 {cx-14:.1f} 78 {cx:.1f} 64 Z" fill="{TANGERINE}"/>'
                f'<path class="flame-in" d="M{cx:.1f} 78 C{cx+7:.1f} 86 {cx+8:.1f} 98 {cx:.1f} 105 C{cx-8:.1f} 98 {cx-7:.1f} 86 {cx:.1f} 78 Z" fill="{BUTTER}"/>'
                f'<text x="{cx - vw / 2:.1f}" y="172" font-family="{FONT_SANS}" font-weight="800" font-size="40" fill="{TEXT}">{esc(val)}</text>'
                f'<text x="{cx - lw / 2:.1f}" y="34" font-family="{FONT_MONO}" font-size="12" fill="{col}">{esc(lbl)}</text>'
                f'<text x="{cx - rw / 2:.1f}" y="200" font-family="{FONT_MONO}" font-size="12" fill="{MUTED}">{esc(rng)}</text>'
            )
        else:
            cols.append(
                f'<text x="{cx - lw / 2:.1f}" y="58" font-family="{FONT_MONO}" font-size="12" fill="{col}">{esc(lbl)}</text>'
                f'<text x="{cx - vw / 2:.1f}" y="132" font-family="{FONT_SANS}" font-weight="800" font-size="40" fill="{TEXT}">{esc(val)}</text>'
                f'<text x="{cx - rw / 2:.1f}" y="178" font-family="{FONT_MONO}" font-size="12" fill="{MUTED}">{esc(rng)}</text>'
            )

    css = """
    .flame{transform-box:fill-box;transform-origin:bottom center;animation:flicker 1.4s ease-in-out infinite}
    .flame-in{transform-box:fill-box;transform-origin:bottom center;animation:flicker 1.1s ease-in-out infinite reverse}
    @keyframes flicker{0%,100%{transform:scaleY(1) scaleX(1)}50%{transform:scaleY(1.08) scaleX(.94)}}
    """
    return wrap_svg(w, h, "".join(cols), tr, "Contribution Streak", css=css)


# ---------------------------------------------------------------------------
# Card 6: Contribution Tetris (1280 x 330)
# ---------------------------------------------------------------------------
def render_tetris(gh: dict[str, Any]) -> str:
    w, h = FULL_W, 330
    tr = CharTracker()
    title = tr.add("mono400", "CONTRIBUTION TETRIS // 53x7 YEAR GRID")

    days = gh["days"][-371:]
    cell, gap = 17, 4
    step = cell + gap
    gx0, gy0 = 76, 98

    # Find busiest day and today
    best_idx = max(range(len(days)), key=lambda i: days[i]["count"]) if days else 0
    today_idx = len(days) - 1

    # Weekday labels
    wd_labels = [(1, "Mon"), (3, "Wed"), (5, "Fri")]
    wd_svg = []
    for row, lbl in wd_labels:
        tr.add("mono400", lbl)
        wd_svg.append(
            f'<text x="{gx0 - 12}" y="{gy0 + row * step + 13}" text-anchor="end" '
            f'font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(lbl)}</text>'
        )

    # Month labels (skip first label if another month starts within 2 columns)
    month_svg = []
    seen_m = set()
    last_m_col = -10
    for i, d in enumerate(days):
        col = i // 7
        ym = d["date"][:7]
        if ym not in seen_m and i % 7 == 0:
            seen_m.add(ym)
            if col - last_m_col >= 3:
                m_name = dt.date.fromisoformat(d["date"]).strftime("%b")
                tr.add("mono400", m_name)
                month_svg.append(
                    f'<text x="{gx0 + col * step}" y="{gy0 - 10}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(m_name)}</text>'
                )
                last_m_col = col

    cells_svg = []
    for i, d in enumerate(days):
        col = i // 7
        row = i % 7
        cx = gx0 + col * step
        cy = gy0 + row * step
        color = HEAT[min(5, d["level"])]
        extra_cls = " today-pulse" if (i == today_idx and not STATIC) else ""
        if STATIC:
            cells_svg.append(
                f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="3.5" fill="{color}"/>'
            )
        else:
            delay = col * 0.11 + row * 0.015
            cells_svg.append(
                f'<rect class="tcell{extra_cls}" style="animation-delay:{delay:.2f}s" '
                f'x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="3.5" fill="{color}"/>'
            )

    # Busiest day tooltip
    b_col, b_row = best_idx // 7, best_idx % 7
    bx = gx0 + b_col * step + cell / 2
    by = gy0 + b_row * step
    b_txt = tr.add("mono400", f"Peak: {days[best_idx]['count']} ({days[best_idx]['date']})") if days else ""
    btw = measure_text(b_txt, "mono400", 11) + 18
    tx = max(gx0, min(w - 30 - btw, bx - btw / 2))
    ty = gy0 - 44

    # Gantry crane on rail above grid
    rail_y = 62
    crane_x_end = gx0 + 52 * step
    crane_svg = ""
    if not STATIC:
        crane_svg = f"""
        <g class="crane">
          <rect x="-18" y="{rail_y - 8}" width="36" height="12" rx="3" fill="{BUTTER}"/>
          <line x1="0" y1="{rail_y + 4}" x2="0" y2="{rail_y + 22}" stroke="{MUTED}" stroke-width="2"/>
          <path d="M-8 {rail_y + 22} L0 {rail_y + 16} L8 {rail_y + 22}" fill="none" stroke="{TEXT}" stroke-width="2"/>
          <rect x="-6" y="{rail_y + 20}" width="12" height="12" rx="2" fill="{TANGERINE}"/>
          <animateTransform attributeName="transform" type="translate"
            values="{gx0},0;{crane_x_end},0;{crane_x_end},0;{gx0},0"
            keyTimes="0;0.38;0.82;1" dur="16s" repeatCount="indefinite"/>
        </g>
        """

    # Legend
    less_txt = tr.add("mono400", "Less")
    more_txt = tr.add("mono400", "More")
    leg_x = w - 210
    leg_y = 290
    leg_boxes = "".join(
        f'<rect x="{leg_x + 38 + i * 20}" y="{leg_y - 11}" width="14" height="14" rx="3" fill="{c}"/>'
        for i, c in enumerate(HEAT)
    )

    defs = f"""
    <linearGradient id="sweepG" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <mask id="gridMask">
      <rect x="{gx0}" y="{gy0}" width="{53 * step}" height="{7 * step}" fill="#FFFFFF"/>
    </mask>
    """

    sweep_el = (
        f'<g mask="url(#gridMask)"><rect class="grid-sweep" x="{gx0 - 140}" y="{gy0}" width="120" height="{7 * step}" fill="url(#sweepG)"/></g>'
        if not STATIC else ""
    )

    css = """
    .tcell{transform-box:fill-box;transform-origin:center;animation:tetrisLoop 16s cubic-bezier(.22,1,.36,1) infinite}
    @keyframes tetrisLoop{
      0%{opacity:0;transform:translateY(-85px)}
      8%{opacity:1;transform:translateY(4px)}
      12%,78%{opacity:1;transform:translateY(0) scale(1)}
      86%{opacity:1;transform:scale(1.22)}
      93%,100%{opacity:0;transform:scale(0.1)}
    }
    .grid-sweep{animation:gSweep 16s ease-in-out infinite}
    @keyframes gSweep{0%,42%{transform:translateX(0)}65%,100%{transform:translateX(1320px)}}
    .today-pulse{stroke:#FFD45C;stroke-width:1.8}
    """

    body = f"""
    <text x="34" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="{gx0}" y1="{rail_y}" x2="{crane_x_end + 18}" y2="{rail_y}" stroke="{BORDER_SOFT}" stroke-width="2"/>
    {crane_svg}
    {''.join(wd_svg)}
    {''.join(month_svg)}
    {''.join(cells_svg)}
    {sweep_el}
    <rect x="{tx:.1f}" y="{ty}" width="{btw:.1f}" height="22" rx="6" fill="{BG_ELEVATED}" stroke="{TANGERINE}" stroke-width="1"/>
    <text x="{tx + 9:.1f}" y="{ty + 15}" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(b_txt)}</text>
    <text x="{leg_x}" y="{leg_y}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(less_txt)}</text>
    {leg_boxes}
    <text x="{leg_x + 164}" y="{leg_y}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(more_txt)}</text>
    """
    return wrap_svg(w, h, body, tr, "Contribution Tetris", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 7: Contribution Activity — Last 60 Days 3D Extruded Ribbon (1280 x 320)
# ---------------------------------------------------------------------------
def _lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02X}{int(g1 + (g2 - g1) * t):02X}{int(b1 + (b2 - b1) * t):02X}"


def render_activity(gh: dict[str, Any]) -> str:
    w, h = FULL_W, 320
    tr = CharTracker()
    title = tr.add("mono400", "CONTRIBUTION ACTIVITY // LAST 60 DAYS 3D RIBBON")

    days60 = gh["days"][-60:]
    if not days60:
        days60 = [{"date": dt.date.today().isoformat(), "count": 0}] * 60
    max_c = max(d["count"] for d in days60) or 1

    x0, x1 = 80.0, 1170.0
    floor_y = 264.0
    dx, dy = 36.0, -24.0
    n = len(days60)
    step_x = (x1 - x0) / max(1, n - 1)
    max_h = 148.0

    # Isometric floor grid
    grid_lines = []
    for k in range(5):
        frac = k / 4.0
        gx_a, gy_a = x0 + dx * frac, floor_y + dy * frac
        gx_b, gy_b = x1 + dx * frac, floor_y + dy * frac
        grid_lines.append(f'<line x1="{gx_a:.1f}" y1="{gy_a:.1f}" x2="{gx_b:.1f}" y2="{gy_b:.1f}" stroke="{BORDER}" stroke-width="1"/>')
    for i in range(0, n, 6):
        px = x0 + i * step_x
        grid_lines.append(f'<line x1="{px:.1f}" y1="{floor_y:.1f}" x2="{px + dx:.1f}" y2="{floor_y + dy:.1f}" stroke="{BORDER}" stroke-width="1"/>')

    pts = []
    for i, d in enumerate(days60):
        px = x0 + i * step_x
        bh = 6.0 + (d["count"] / max_c) * max_h
        py = floor_y - bh
        pts.append((px, py, d["count"], d["date"]))

    # Roof quads shaded butter -> tangerine by height
    roof_quads = []
    for i in range(n - 1):
        px0, py0, c0, _ = pts[i]
        px1, py1, c1, _ = pts[i + 1]
        avg_t = ((c0 + c1) / 2.0) / max_c
        col = _lerp_hex(BUTTER, TANGERINE, avg_t)
        roof_quads.append(
            f'<polygon points="{px0:.1f},{py0:.1f} {px1:.1f},{py1:.1f} '
            f'{px1 + dx:.1f},{py1 + dy:.1f} {px0 + dx:.1f},{py0 + dy:.1f}" '
            f'fill="{col}" fill-opacity="0.92" stroke="{BG_CARD}" stroke-width="0.6"/>'
        )

    # Front face polygon
    ridge_cmds = " ".join(f"{'M' if i == 0 else 'L'} {px:.1f} {py:.1f}" for i, (px, py, _, _) in enumerate(pts))
    front_poly = (
        " ".join(f"{px:.1f},{py:.1f}" for px, py, _, _ in pts)
        + f" {x1:.1f},{floor_y:.1f} {x0:.1f},{floor_y:.1f}"
    )

    # Peak tag
    peak_i = max(range(n), key=lambda i: pts[i][2])
    pk_x, pk_y, pk_c, pk_d = pts[peak_i]
    pk_txt = tr.add("mono400", f"PEAK {pk_c} ({pk_d})")
    pkw = measure_text(pk_txt, "mono400", 11) + 18
    tag_x = max(70.0, min(w - 40.0 - pkw, pk_x - pkw / 2.0))
    tag_y = max(52.0, pk_y - 56.0)

    defs = f"""
    <linearGradient id="ribbonFront" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{BG_CARD}" stop-opacity="0.25"/>
    </linearGradient>
    """

    css = """
    .ribbon-rise{animation:ribRise 1s cubic-bezier(.16,1,.36,1) both}
    @keyframes ribRise{from{transform:scaleY(0.05)}to{transform:scaleY(1)}}
    """

    ridge_rider = ""
    if not STATIC:
        ridge_rider = (
            f'<circle r="5.5" fill="{TEXT}" stroke="{TANGERINE}" stroke-width="2.5">'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_cmds}"/>'
            f'</circle>'
        )
    else:
        ridge_rider = f'<circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="5.5" fill="{TEXT}" stroke="{TANGERINE}" stroke-width="2.5"/>'

    ribbon_cls = f' class="ribbon-rise" style="transform-origin:640px {floor_y}px"' if not STATIC else ""
    d_start = tr.add("mono400", days60[0]["date"])
    d_end = tr.add("mono400", days60[-1]["date"])

    body = f"""
    <text x="34" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    {''.join(grid_lines)}
    <g{ribbon_cls}>
      <polygon points="{front_poly}" fill="url(#ribbonFront)"/>
      {''.join(roof_quads)}
      <path d="{ridge_cmds}" fill="none" stroke="{BUTTER}" stroke-width="2"/>
      {ridge_rider}
    </g>
    <rect x="{tag_x:.1f}" y="{tag_y:.1f}" width="{pkw:.1f}" height="22" rx="6" fill="{BG_ELEVATED}" stroke="{BUTTER}" stroke-width="1"/>
    <text x="{tag_x + 9:.1f}" y="{tag_y + 15:.1f}" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(pk_txt)}</text>
    <text x="{x0:.1f}" y="{floor_y + 26:.1f}" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(d_start)}</text>
    <text x="{x1:.1f}" y="{floor_y + 26:.1f}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(d_end)}</text>
    """
    return wrap_svg(w, h, body, tr, "Contribution Activity 3D Ribbon", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 8: Trophy Cabinet — 7 Auto-Ranked 3D Metal Trophies (1280 x 320)
# ---------------------------------------------------------------------------
def render_trophies(gh: dict[str, Any]) -> str:
    w, h = FULL_W, 320
    tr = CharTracker()
    title = tr.add("mono400", "TROPHY CABINET // AUTO-RANKED")

    specs = [
        ("COMMITS", gh["commits"], (100, 400, 1000)),
        ("STARS", gh["stars"], (10, 35, 100)),
        ("PRS", gh["prs"], (5, 20, 60)),
        ("REPOS", gh["repos"], (5, 12, 25)),
        ("FOLLOWERS", gh["followers"], (10, 25, 75)),
        ("ISSUES", gh["issues"], (5, 15, 40)),
        ("YEARS", gh["years"], (1, 2, 4)),
    ]

    defs = f"""
    <linearGradient id="metalGold" x1="-100%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#9A6B12"/>
      <stop offset="35%" stop-color="{BUTTER}"/>
      <stop offset="50%" stop-color="#FFF5CC"/>
      <stop offset="65%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="#9A6B12"/>
      {'' if STATIC else '<animate attributeName="x1" values="-100%;100%;-100%" dur="6s" repeatCount="indefinite"/><animate attributeName="x2" values="100%;300%;100%" dur="6s" repeatCount="indefinite"/>'}
    </linearGradient>
    <linearGradient id="metalSilver" x1="-100%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#6B7078"/>
      <stop offset="40%" stop-color="#D7DCE3"/>
      <stop offset="50%" stop-color="#FFFFFF"/>
      <stop offset="60%" stop-color="#D7DCE3"/>
      <stop offset="100%" stop-color="#6B7078"/>
      {'' if STATIC else '<animate attributeName="x1" values="-100%;100%;-100%" dur="6s" repeatCount="indefinite"/><animate attributeName="x2" values="100%;300%;100%" dur="6s" repeatCount="indefinite"/>'}
    </linearGradient>
    <linearGradient id="metalBronze" x1="-100%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#6E351A"/>
      <stop offset="40%" stop-color="{TANGERINE}"/>
      <stop offset="50%" stop-color="#FFD1AD"/>
      <stop offset="60%" stop-color="{TANGERINE}"/>
      <stop offset="100%" stop-color="#6E351A"/>
      {'' if STATIC else '<animate attributeName="x1" values="-100%;100%;-100%" dur="6s" repeatCount="indefinite"/><animate attributeName="x2" values="100%;300%;100%" dur="6s" repeatCount="indefinite"/>'}
    </linearGradient>
    <radialGradient id="spotGrad" cx="50%" cy="0%" r="90%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </radialGradient>
    """

    items_svg = []
    col_w = (w - 60) / 7.0
    for i, (lbl, val, (t_b, t_s, t_g)) in enumerate(specs):
        cx = 30 + col_w * i + col_w / 2.0
        if val >= t_g:
            tier, grad, rank_ch, next_t = "GOLD", "url(#metalGold)", "S", t_g
        elif val >= t_s:
            tier, grad, rank_ch, next_t = "SILVER", "url(#metalSilver)", "A", t_g
        else:
            tier, grad, rank_ch, next_t = "BRONZE", "url(#metalBronze)", "B", t_s

        pct = min(1.0, val / max(1, next_t))
        val_s = f"{val}"
        tr.add("mono400", lbl)
        tr.add("mono400", val_s)
        tr.add("sans800", rank_ch)
        tr.add("mono400", tier)

        lw = measure_text(lbl, "mono400", 11)
        vw = measure_text(val_s, "mono400", 11)
        rw = measure_text(rank_ch, "sans800", 20)
        tw = measure_text(tier, "mono400", 10)

        float_cls = f' class="t-float" style="animation-delay:{i * 0.25:.2f}s"' if not STATIC else ""
        items_svg.append(
            f'<polygon points="{cx - 46:.1f},58 {cx + 46:.1f},58 {cx + 66:.1f},230 {cx - 66:.1f},230" fill="url(#spotGrad)"/>'
            f'<g{float_cls}>'
            f'  <path d="M{cx - 26:.1f} 96 L{cx + 26:.1f} 96 L{cx + 20:.1f} 146 Q{cx:.1f} 162 {cx - 20:.1f} 146 Z" fill="{grad}"/>'
            f'  <path d="M{cx - 26:.1f} 102 C{cx - 40:.1f} 102 {cx - 40:.1f} 126 {cx - 23:.1f} 128" fill="none" stroke="{grad}" stroke-width="4" stroke-linecap="round"/>'
            f'  <path d="M{cx + 26:.1f} 102 C{cx + 40:.1f} 102 {cx + 40:.1f} 126 {cx + 23:.1f} 128" fill="none" stroke="{grad}" stroke-width="4" stroke-linecap="round"/>'
            f'  <rect x="{cx - 5:.1f}" y="152" width="10" height="18" fill="{grad}"/>'
            f'  <rect x="{cx - 18:.1f}" y="170" width="36" height="8" rx="3" fill="{grad}"/>'
            f'  <text x="{cx - rw / 2:.1f}" y="132" font-family="{FONT_SANS}" font-weight="800" font-size="20" fill="{DARK_TEXT}">{esc(rank_ch)}</text>'
            f'</g>'
            f'<ellipse cx="{cx:.1f}" cy="204" rx="44" ry="10" fill="{BG_ELEVATED}" stroke="{BORDER_SOFT}"/>'
            f'<rect x="{cx - 44:.1f}" y="204" width="88" height="20" fill="{BG_ELEVATED}" stroke="{BORDER}"/>'
            f'<text x="{cx - tw / 2:.1f}" y="218" font-family="{FONT_MONO}" font-size="10" fill="{TEXT}">{esc(tier)}</text>'
            f'<text x="{cx - lw / 2:.1f}" y="246" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(lbl)}</text>'
            f'<text x="{cx - vw / 2:.1f}" y="264" font-family="{FONT_MONO}" font-size="11" fill="{MUTED}">{esc(val_s)}</text>'
            f'<rect x="{cx - 44:.1f}" y="276" width="88" height="5" rx="2.5" fill="{BG_MUTED}"/>'
            f'<rect x="{cx - 44:.1f}" y="276" width="{88 * pct:.1f}" height="5" rx="2.5" fill="{TANGERINE}"/>'
        )

    css = """
    .t-float{animation:tFloat 3.4s ease-in-out infinite}
    @keyframes tFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
    """
    body = f"""
    <text x="34" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="34" y1="52" x2="{w - 34}" y2="52" stroke="{BORDER}" stroke-width="1"/>
    {''.join(items_svg)}
    """
    return wrap_svg(w, h, body, tr, "Trophy Cabinet", css=css, defs=defs)


# ---------------------------------------------------------------------------
# Card 9: GitHub Achievements — Hexagon Badges (1280 x 260)
# ---------------------------------------------------------------------------
def _hex_points(cx: float, cy: float, r: float) -> str:
    return " ".join(
        f"{cx + r * math.cos(math.radians(60 * k - 30)):.1f},{cy + r * math.sin(math.radians(60 * k - 30)):.1f}"
        for k in range(6)
    )


def render_achievements(achievements: list[dict[str, Any]]) -> str:
    w, h = FULL_W, 260
    tr = CharTracker()
    title = tr.add("mono400", "GITHUB ACHIEVEMENTS // HEX BADGES")

    accents = [TANGERINE, BUTTER, SAGE, BLUSH, TANGERINE, BUTTER]
    glyphs = [
        # Pull shark fin / merge
        lambda cx, cy, col: f'<path d="M{cx-12} {cy+10} C{cx-10} {cy-10} {cx+4} {cy-14} {cx+12} {cy-12} C{cx+6} {cy-2} {cx+8} {cy+6} {cx+12} {cy+10} Z" fill="{col}"/>',
        # Lightning bolt (Quickdraw)
        lambda cx, cy, col: f'<polygon points="{cx+2},{cy-15} {cx-10},{cy+2} {cx-1},{cy+2} {cx-4},{cy+15} {cx+10},{cy-2} {cx+1},{cy-2}" fill="{col}"/>',
        # Rocket / YOLO
        lambda cx, cy, col: f'<path d="M{cx} {cy-16} C{cx+10} {cy-6} {cx+10} {cy+6} {cx} {cy+14} C{cx-10} {cy+6} {cx-10} {cy-6} {cx} {cy-16} Z" fill="{col}"/>',
        # Pair / two circles
        lambda cx, cy, col: f'<circle cx="{cx-7}" cy="{cy-4}" r="6" fill="{col}"/><circle cx="{cx+7}" cy="{cy+4}" r="6" fill="{TEXT}"/>',
        # Star (Starstruck)
        lambda cx, cy, col: f'<polygon points="{cx},{cy-15} {cx+4},{cy-4} {cx+15},{cy-4} {cx+6},{cy+3} {cx+10},{cy+14} {cx},{cy+7} {cx-10},{cy+14} {cx-6},{cy+3} {cx-15},{cy-4} {cx-4},{cy-4}" fill="{col}"/>',
        # Brain / Spark
        lambda cx, cy, col: f'<circle cx="{cx}" cy="{cy}" r="11" fill="none" stroke="{col}" stroke-width="3"/><circle cx="{cx}" cy="{cy}" r="4" fill="{col}"/>',
    ]

    badges_svg = []
    n = max(1, len(achievements[:6]))
    col_w = (w - 60) / n
    for i, ach in enumerate(achievements[:6]):
        cx = 30 + col_w * i + col_w / 2.0
        cy = 128.0
        col = accents[i % len(accents)]
        name = ach["name"]
        tier = ach["tier"]
        tr.add("sans700", name)
        tr.add("mono400", tier)

        nw = measure_text(name, "sans700", 14)
        tw = measure_text(tier, "mono400", 11) + 14
        flip_cls = f' class="hex-flip" style="animation-delay:{i * 0.45:.2f}s"' if not STATIC else ""

        badges_svg.append(
            f'<g{flip_cls}>'
            f'  <polygon points="{_hex_points(cx, cy, 46)}" fill="{BG_ELEVATED}" stroke="{col}" stroke-width="2.5"/>'
            f'  <polygon points="{_hex_points(cx, cy, 38)}" fill="none" stroke="{BORDER_SOFT}" stroke-width="1"/>'
            f'  {glyphs[i % len(glyphs)](cx, cy, col)}'
            f'  <rect x="{cx + 16:.1f}" y="{cy + 20:.1f}" width="{tw:.1f}" height="20" rx="10" fill="{col}"/>'
            f'  <text x="{cx + 16 + tw / 2:.1f}" y="{cy + 34:.1f}" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" fill="{DARK_TEXT}">{esc(tier)}</text>'
            f'</g>'
            f'<text x="{cx - nw / 2:.1f}" y="206" font-family="{FONT_SANS}" font-weight="700" font-size="14" fill="{TEXT}">{esc(name)}</text>'
        )

    css = """
    .hex-flip{transform-box:fill-box;transform-origin:center;animation:hexFlip 8s ease-in-out infinite}
    @keyframes hexFlip{0%,75%,100%{transform:scaleX(1)}85%{transform:scaleX(0.12)}}
    """
    body = f"""
    <text x="34" y="38" font-family="{FONT_MONO}" font-size="13" fill="{MUTED}">{esc(title)}</text>
    <line x1="34" y1="52" x2="{w - 34}" y2="52" stroke="{BORDER}" stroke-width="1"/>
    {''.join(badges_svg)}
    """
    return wrap_svg(w, h, body, tr, "GitHub Achievements", css=css)


# ---------------------------------------------------------------------------
# Card 10: Competitive Programming — 4 Solid-Colour Cards (630 x 210 each)
# ---------------------------------------------------------------------------
def render_cp_cards(cp: dict[str, Any]) -> dict[str, str]:
    cards_cfg = [
        (
            "cp-leetcode.svg", "leetcode", "LeetCode", TANGERINE,
            f"@{cp['leetcode']['username']}",
            str(cp["leetcode"]["solved"]),
            "Problems Solved",
            f"Easy {cp['leetcode']['easy']} · Med {cp['leetcode']['medium']} · Hard {cp['leetcode']['hard']}",
            min(1.0, cp["leetcode"]["solved"] / 500.0),
        ),
        (
            "cp-codechef.svg", "codechef", "CodeChef", BLUSH,
            f"@{cp['codechef']['username']}",
            str(cp["codechef"]["rating"]),
            f"Rating · {cp['codechef']['stars']}★ {cp['codechef']['division']}",
            f"{cp['codechef']['solved']} Problems Solved",
            min(1.0, cp["codechef"]["rating"] / 1600.0),
        ),
        (
            "cp-gfg.svg", "geeksforgeeks", "GeeksforGeeks", SAGE,
            f"@{cp['gfg']['username']}",
            str(cp["gfg"]["solved"]),
            f"Solved · Score {cp['gfg']['score']}",
            f"Institute Rank {cp['gfg']['institute_rank']}",
            min(1.0, cp["gfg"]["solved"] / 150.0),
        ),
        (
            "cp-hackerrank.svg", "hackerrank", "HackerRank", BUTTER,
            f"@{cp['hackerrank']['username']}",
            f"{cp['hackerrank']['top_stars']}★",
            "Top Badge Stars",
            f"{cp['hackerrank']['total_solved']} Challenges Solved",
            min(1.0, cp["hackerrank"]["total_solved"] / 100.0),
        ),
    ]

    out: dict[str, str] = {}
    w, h = HALF_W, 210
    for idx, (fname, slug, name, bg, handle, big_val, sub1, sub2, pct) in enumerate(cards_cfg):
        tr = CharTracker()
        tr.add("sans800", name)
        tr.add("mono400", handle)
        tr.add("sans800", big_val)
        tr.add("sans700", sub1)
        tr.add("mono400", sub2)

        defs = f"""
        <clipPath id="cpClip{idx}"><rect x="0" y="0" width="{w}" height="{h}" rx="{RADIUS}"/></clipPath>
        <linearGradient id="shine{idx}" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
          <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
        </linearGradient>
        """
        css = """
        .cp-float{animation:cpFloat 4s ease-in-out infinite}
        @keyframes cpFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}
        .cp-shine{animation:cpShine 5.5s ease-in-out infinite}
        @keyframes cpShine{0%,60%{transform:translateX(-220px) skewX(-18deg)}85%,100%{transform:translateX(760px) skewX(-18deg)}}
        """
        shine = f'<rect class="cp-shine anim-only" x="0" y="0" width="140" height="{h}" fill="url(#shine{idx})"/>' if not STATIC else ""
        flt = f' class="cp-float" style="animation-delay:{idx * 0.3:.2f}s"' if not STATIC else ""

        body = f"""
        <g clip-path="url(#cpClip{idx})">
          <rect x="0" y="0" width="{w}" height="{h}" rx="{RADIUS}" fill="{bg}"/>
          {icon_svg(slug, w - 185, 22, 165, DARK_TEXT, opacity=0.11)}
          <g{flt}>
            {icon_svg(slug, 28, 26, 28, DARK_TEXT)}
            <text x="66" y="47" font-family="{FONT_SANS}" font-weight="800" font-size="22" fill="{DARK_TEXT}">{esc(name)}</text>
            <text x="{w - 28}" y="45" text-anchor="end" font-family="{FONT_MONO}" font-size="13" fill="{DARK_MUTED}">{esc(handle)}</text>
            <text x="28" y="122" font-family="{FONT_SANS}" font-weight="800" font-size="54" fill="{DARK_TEXT}">{esc(big_val)}</text>
            <text x="28" y="150" font-family="{FONT_SANS}" font-weight="700" font-size="15" fill="{DARK_TEXT}">{esc(sub1)}</text>
            <text x="28" y="172" font-family="{FONT_MONO}" font-size="12" fill="{DARK_MUTED}">{esc(sub2)}</text>
            <rect x="28" y="186" width="{w - 56}" height="7" rx="3.5" fill="{DARK_TEXT}" fill-opacity="0.18"/>
            <rect x="28" y="186" width="{(w - 56) * pct:.1f}" height="7" rx="3.5" fill="{DARK_TEXT}"/>
          </g>
          {shine}
        </g>
        """
        out[fname] = wrap_svg(w, h, body, tr, f"{name} Competitive Programming", css=css, defs=defs, draw_frame=False)
    return out


# ---------------------------------------------------------------------------
# Card 11: 4 Pinned-Repo Project Cards (630 x 220 each)
# ---------------------------------------------------------------------------
def render_project_cards() -> dict[str, str]:
    out: dict[str, str] = {}
    w, h = HALF_W, 220
    for idx, proj in enumerate(PROJECTS):
        tr = CharTracker()
        repo = tr.add("sans800", proj["repo"])
        pub = tr.add("mono400", "Public")
        lang = tr.add("mono400", proj["lang"])
        lines = wrap_text(proj["desc"], "sans500", 14.5, w - 60)[:2]
        for ln in lines:
            tr.add("sans500", ln)

        # Tech-logo chips
        chips = []
        cx = 28.0
        for slug in proj["tech"]:
            title = ICONS.get(slug, {}).get("title", slug)
            tr.add("mono400", title)
            cw = measure_text(title, "mono400", 11) + 34
            chips.append(
                f'<rect x="{cx:.1f}" y="164" width="{cw:.1f}" height="28" rx="14" fill="{DARK_TEXT}" fill-opacity="0.12"/>'
                f'{icon_svg(slug, cx + 9, 171, 14, DARK_TEXT)}'
                f'<text x="{cx + 28:.1f}" y="182" font-family="{FONT_MONO}" font-size="11" fill="{DARK_TEXT}">{esc(title)}</text>'
            )
            cx += cw + 8

        pw = measure_text(pub, "mono400", 11) + 18
        rw = measure_text(repo, "sans800", 24)
        lw = measure_text(lang, "mono400", 11) + 26

        desc_svg = "".join(
            f'<text x="28" y="{96 + li * 22}" font-family="{FONT_SANS}" font-weight="500" font-size="14.5" fill="{DARK_MUTED}">{esc(ln)}</text>'
            for li, ln in enumerate(lines)
        )

        body = f"""
        <rect x="0" y="0" width="{w}" height="{h}" rx="{RADIUS}" fill="{proj['color']}"/>
        <text x="28" y="48" font-family="{FONT_SANS}" font-weight="800" font-size="24" fill="{DARK_TEXT}">{esc(repo)}</text>
        <rect x="{28 + rw + 12:.1f}" y="29" width="{pw:.1f}" height="22" rx="11" fill="none" stroke="{DARK_TEXT}" stroke-opacity="0.45" stroke-width="1.2"/>
        <text x="{28 + rw + 12 + pw / 2:.1f}" y="44" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" fill="{DARK_TEXT}">{esc(pub)}</text>

        <rect x="{w - 28 - lw:.1f}" y="29" width="{lw:.1f}" height="24" rx="12" fill="{DARK_TEXT}"/>
        <circle cx="{w - 28 - lw + 12:.1f}" cy="41" r="4" fill="{proj['color']}"/>
        <text x="{w - 28 - lw + 21:.1f}" y="45" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(lang)}</text>

        {desc_svg}
        {''.join(chips)}
        """
        out[f"repo-{proj['slug']}.svg"] = wrap_svg(w, h, body, tr, f"{proj['repo']} Project Card", draw_frame=False)
    return out


# ---------------------------------------------------------------------------
# Card 12: 7 Link Buttons (172 x 58 each) + Monospace Footer (1280 x 88)
# ---------------------------------------------------------------------------
def render_buttons_and_footer() -> dict[str, str]:
    out: dict[str, str] = {}
    buttons = [
        ("btn-email.svg", "gmail", "Email", TANGERINE),
        ("btn-linkedin.svg", "linkedin", "LinkedIn", BUTTER),
        ("btn-leetcode.svg", "leetcode", "LeetCode", TANGERINE),
        ("btn-codechef.svg", "codechef", "CodeChef", BLUSH),
        ("btn-gfg.svg", "geeksforgeeks", "GFG", SAGE),
        ("btn-hackerrank.svg", "hackerrank", "HackerRank", BUTTER),
        ("btn-github.svg", "github", "GitHub", SAGE),
    ]
    bw, bh = 172, 58
    for fname, slug, label, glow in buttons:
        tr = CharTracker()
        tr.add("sans700", label)
        tw = measure_text(label, "sans700", 14)
        total_w = 20 + 8 + tw
        sx = (bw - total_w) / 2.0
        css = """
        .glow-line{animation:glowPulse 3s ease-in-out infinite}
        @keyframes glowPulse{0%,100%{opacity:0.45}50%{opacity:1}}
        """
        gl_cls = ' class="glow-line"' if not STATIC else ""
        body = f"""
        {icon_svg(slug, sx, 19, 18, TEXT)}
        <text x="{sx + 26:.1f}" y="33" font-family="{FONT_SANS}" font-weight="700" font-size="14" fill="{TEXT}">{esc(label)}</text>
        <rect{gl_cls} x="22" y="{bh - 7}" width="{bw - 44}" height="3" rx="1.5" fill="{glow}"/>
        """
        out[fname] = wrap_svg(bw, bh, body, tr, f"{label} link button", css=css)

    # Footer
    fw, fh = FULL_W, 88
    tr_f = CharTracker()
    msg = tr_f.add("mono400", "Thanks for stopping by — let's build something that scales.")
    mw = measure_text(msg, "mono400", 16)
    mx = (fw - mw) / 2.0

    defs_f = f'<clipPath id="typeClip"><rect x="{mx:.1f}" y="20" width="{mw + 4:.1f}" height="44"/></clipPath>'
    if STATIC:
        f_body = (
            f'<text x="{mx:.1f}" y="50" font-family="{FONT_MONO}" font-size="16" fill="{TEXT}">{esc(msg)}</text>'
            f'<rect x="{mx + mw + 6:.1f}" y="34" width="10" height="20" rx="2" fill="{TANGERINE}"/>'
        )
        f_css = ""
    else:
        f_css = f"""
        .type-reveal{{animation:typeOut 9s steps({len(msg)},end) infinite}}
        @keyframes typeOut{{0%{{width:0}}55%,88%{{width:{mw + 4:.1f}px}}100%{{width:0}}}}
        .f-cursor{{animation:blinkF .85s steps(2,start) infinite}}
        @keyframes blinkF{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
        """
        f_body = (
            f'<defs><clipPath id="tMask"><rect class="type-reveal" x="{mx:.1f}" y="20" width="{mw + 4:.1f}" height="44"/></clipPath></defs>'
            f'<text clip-path="url(#tMask)" x="{mx:.1f}" y="50" font-family="{FONT_MONO}" font-size="16" fill="{TEXT}">{esc(msg)}</text>'
            f'<rect class="f-cursor" x="{mx + mw + 8:.1f}" y="34" width="10" height="20" rx="2" fill="{TANGERINE}"/>'
        )
    out["footer.svg"] = wrap_svg(fw, fh, f_body, tr_f, "Profile Footer", css=f_css, defs=defs_f)
    return out


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    gh = fetch_github_data()
    achievements = fetch_achievements()
    cp = fetch_coding_stats()
    avatar_b64, tiles = fetch_avatar_and_tiles(gh["avatar_url"])

    outputs: dict[str, str] = {
        "header.svg": render_header(gh, avatar_b64, tiles),
        "about.svg": render_about(avatar_b64),
        "stack.svg": render_stack(),
        "stats.svg": render_stats(gh),
        "languages.svg": render_languages(gh),
        "terrain.svg": render_terrain(gh),
        "streak.svg": render_streak(gh),
        "tetris.svg": render_tetris(gh),
        "activity.svg": render_activity(gh),
        "trophies.svg": render_trophies(gh),
        "achievements.svg": render_achievements(achievements),
    }
    outputs.update(render_cp_cards(cp))
    outputs.update(render_project_cards())
    outputs.update(render_buttons_and_footer())

    for fname, content in outputs.items():
        (CARDS_DIR / fname).write_text(content, encoding="utf-8")

    mode = "STATIC=1" if STATIC else "animated"
    print(f"Rendered {len(outputs)} SVG cards ({mode}, data={gh['source']}) into {CARDS_DIR}")


if __name__ == "__main__":
    main()
