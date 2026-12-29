"""
Profile generator for github.com/alaricXshiran.

Runs daily in GitHub Actions. It looks up your public repos and rebuilds:
  - assets/header-{light,dark}.svg    : name, role and live stats
  - assets/projects-{light,dark}.svg  : one card per project (grows as you add repos)
  - README.md                         : the projects table between the PROJECTS markers

Light and dark versions are made so the images match GitHub's theme.
Only uses the Python standard library, so the Action needs no installs.
Local test without the API:  python scripts/profile.py --sample sample.json
"""

import json
import math
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape

USER = os.environ.get("GH_USER", "alaricXshiran")

# Repos that never appear (the profile repo itself is skipped automatically)
EXCLUDE = {"hackto-night-challenges"}

# Repos shown first, in this order. Everything else follows, most recently updated first.
FEATURED = ["BankApi", "Pschool", "ESP32-GPS-Navigator", "StitchMonitor", "alaricXshiran.github.io"]

# Hand-written descriptions. A repo not listed here uses its GitHub "About" text.
DESCRIPTIONS = {
    "BankApi": "Bank account REST API with JWT auth, rate limiting, automated tests and CI.",
    "Pschool": "Parent and student management app: ASP.NET Core API with a Blazor WebAssembly client.",
    "ESP32-GPS-Navigator": "Handheld GPS and compass navigator with OLED display and Wi-Fi waypoint manager.",
    "StitchMonitor": "IoT system tracking sewing machine run time, with a live web dashboard.",
    "alaricXshiran.github.io": "Personal portfolio website built with React and deployed to GitHub Pages.",
    "offline-calculator": "Offline scientific calculator for Android and web, in English, Sinhala and Tamil.",
    "store-app": "Offline billing and stock software for shops on Windows. In development.",
    "tourism-site": "Demo tour company website with a trip planner and four currencies, built with Astro.",
    "reactAI": "AI legal assistant for Sri Lankan law, built on the MERN stack with Gemini.",
    "form-creator": "React form builder with a live preview panel.",
    "my-api": "Secured Express API with API-key auth, rate limiting and CORS.",
    "ABC_movies": "Cinema ticket booking system with seat selection and PayHere payments.",
    "GTFproject": "Community platform for reporting garbage spots on a Google Map.",
    "Income_management_FormApp": "C# Windows Forms app for tracking income and expenses.",
}

# Friendlier display names for repos whose names are hard to read
DISPLAY_NAMES = {"alaricXshiran.github.io": "Portfolio", "Income_management_FormApp": "IncomeManager",
                 "ABC_movies": "ABC Movies", "GTFproject": "GarbageSpotter",
                 "offline-calculator": "ACalculator", "tourism-site": "Serendib Trails",
                 "store-app": "Store App"}

# Header text
NAME = "Alaric Shiran"
ROLE = "Software Engineer"
FOCUS = ".NET  ·  Full-stack web  ·  Mobile apps  ·  Embedded systems"
LOCATION = "Colombo, Sri Lanka"

# GitHub's colours for common languages, used for the dot on each card
LANG_COLORS = {
    "C#": "#178600", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "C++": "#f34b7d",
    "C": "#555555", "PHP": "#4F5D95", "Java": "#b07219", "Python": "#3572A5",
    "HTML": "#e34c26", "CSS": "#563d7c", "Shell": "#89e051",
    "Kotlin": "#A97BFF", "Dart": "#00B4AB", "Astro": "#ff5a03",
}

# GitHub's own light and dark colours, so the images blend into the page
THEMES = {
    "light": {"card": "#ffffff", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e",
              "accent": "#0969da", "chip": "#ddf4ff"},
    "dark": {"card": "#0d1117", "border": "#30363d", "text": "#e6edf3", "muted": "#9198a1",
             "accent": "#4493f8", "chip": "#121d2f"},
}
# Snake and bunny colours: (main, darker shade) for light and dark themes
PALETTE = {
    "light": [("#2da44e", "#116329"), ("#0969da", "#033d8b"), ("#8250df", "#512a97"),
              ("#d4a72c", "#7d4e00"), ("#cf222e", "#82071e")],
    "dark": [("#3fb950", "#196c2e"), ("#4493f8", "#0d419d"), ("#a371f7", "#553098"),
             ("#e3b341", "#845306"), ("#f85149", "#8e1519")],
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def fetch_repos():
    """Ask the GitHub API for this user's public repos."""
    url = f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:  # a token raises the API rate limit; the data is public either way
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def _date(iso):
    """Parse a GitHub date like 2026-11-28T09:00:00Z."""
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def pick_projects(repos):
    """Drop forks, archived and excluded repos, then put featured ones first."""
    keep = [r for r in repos
            if not r.get("fork") and not r.get("archived") and not r.get("private")
            and r["name"].lower() != USER.lower() and r["name"] not in EXCLUDE]
    rank = {name: i for i, name in enumerate(FEATURED)}
    featured = sorted([r for r in keep if r["name"] in rank], key=lambda r: rank[r["name"]])
    others = sorted([r for r in keep if r["name"] not in rank], key=lambda r: r["pushed_at"], reverse=True)
    return featured + others


def wrap(text, width, lines=2):
    """Split text into up to `lines` lines of about `width` characters."""
    out, cur = [], ""
    for word in (text or "").split():
        if len(cur) + len(word) + 1 > width and cur:
            out.append(cur)
            cur = ""
        cur += ("" if not cur else " ") + word
    out.append(cur)
    if len(out) > lines:  # too long: cut the last line with an ellipsis
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip() + "…"
    return [escape(line) for line in out]


def header_svg(projects, t):
    """Clean header: name, role, focus areas and three live stats."""
    count = len(projects)
    langs = len({r["language"] for r in projects if r.get("language")})
    dates = [_date(r["created_at"]) for r in projects if r.get("created_at")]
    years = max(1, datetime.now(timezone.utc).year - min(dates).year) if dates else 1
    w, h = 880, 170
    stats = [(f"{count}", "Public projects"), (f"{langs}", "Languages"), (f"{years}+", "Years building")]
    stat_svg = ""
    for i, (num, label) in enumerate(stats):
        x = 600 + i * 95
        stat_svg += (f'<text x="{x}" y="86" text-anchor="middle" font-size="26" font-weight="600" fill="{t["text"]}">{num}</text>'
                     f'<text x="{x}" y="108" text-anchor="middle" font-size="11.5" fill="{t["muted"]}">{label}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{NAME}, {ROLE}">
<!-- Profile header; regenerated daily by scripts/profile.py -->
<style>
  text {{ font-family: {FONT}; }}
  /* One gentle fade-in when the page opens */
  .in {{ opacity: 0; animation: in .7s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
</style>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
<rect x="1" y="1" width="6" height="{h-2}" rx="3" fill="{t['accent']}"/>
<g class="in">
  <text x="40" y="66" font-size="34" font-weight="600" fill="{t['text']}">{NAME}</text>
  <text x="40" y="96" font-size="17" fill="{t['accent']}">{ROLE}</text>
  <text x="40" y="124" font-size="13.5" fill="{t['muted']}">{escape(FOCUS)}</text>
  <text x="40" y="146" font-size="12.5" fill="{t['muted']}">{LOCATION}</text>
  <line x1="545" y1="40" x2="545" y2="130" stroke="{t['border']}"/>
  {stat_svg}
</g>
</svg>
"""


import heapq
import random

R = 10            # card corner radius
SNAKE_SPEED = 160 # px/s while hunting
LEAD_SPEED = 125  # px/s: the lead bunny (and the snake when it just trails behind it)
BABY_SPEED = 105  # px/s: baby bunnies running round their cards
TAIL = 190        # snake length in px
TRAIL_GAP = 140   # how far the snake stays behind the lead bunny when not hunting
DT = 0.05         # simulation step in seconds


def card_points(x, y, w, h, step=8):
    """Points round a card's border, clockwise from its top-left, about `step` px apart."""
    pts = []

    def line(x0, y0, x1, y1):
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / step))
        pts.extend((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n))

    def arc(cx, cy, a0):
        pts.extend((cx + R * math.cos(math.radians(a0 + 22.5 * k)),
                    cy + R * math.sin(math.radians(a0 + 22.5 * k))) for k in range(4))

    x1, y1 = x + w, y + h
    line(x + R, y, x1 - R, y); arc(x1 - R, y + R, -90)
    line(x1, y + R, x1, y1 - R); arc(x1 - R, y1 - R, 0)
    line(x1 - R, y1, x + R, y1); arc(x + R, y1 - R, 90)
    line(x, y1 - R, x, y + R); arc(x + R, y + R, 180)
    return [(round(px, 1), round(py, 1)) for px, py in pts]


class Graph:
    """Card borders joined by short bridges across the gaps: where the snake and bunnies can go."""

    def __init__(self, boxes):
        self.pts, self.adj, self.loops = [], [], []
        for (x, y, w, h) in boxes:
            ids = [self._add(p) for p in card_points(x, y, w, h)]
            for i in range(len(ids)):
                self._link(ids[i], ids[(i + 1) % len(ids)])
            self.loops.append(ids)
        # Crossings between neighbouring cards (every 3rd point, so they're spaced out):
        # straight across the gap, plus diagonal shortcuts between nearby corners.
        corners = [set(p for p in ids if self._is_corner(i, p, boxes)) for i, ids in enumerate(self.loops)]
        for i, (ax, ay, aw, ah) in enumerate(boxes):
            for j, (bx, by, bw, bh) in enumerate(boxes):
                if j <= i:
                    continue
                for n, u in enumerate(self.loops[i]):
                    for v in self.loops[j]:
                        (ux, uy), (vx, vy) = self.pts[u], self.pts[v]
                        across = (abs(uy - vy) < .6 and 0 < abs(ux - vx) <= 30 and ay + R < uy < ay + ah - R) or \
                                 (abs(ux - vx) < .6 and 0 < abs(uy - vy) <= 30 and ax + R < ux < ax + aw - R)
                        if across and n % 3 == 0:
                            self._hop(u, v)
                        elif u in corners[i] and v in corners[j] and 18 < math.dist((ux, uy), (vx, vy)) <= 34:
                            self._hop(u, v)          # diagonal shortcut between corners

    def _is_corner(self, card, pid, boxes):
        """True if the point lies on one of the card's four rounded corners."""
        x, y, w, h = boxes[card]
        px, py = self.pts[pid]
        return (px < x + R or px > x + w - R) and (py < y + R or py > y + h - R)

    def _hop(self, u, v, steps=6):
        """Join u and v with a small leap: an arc of extra points bulging to one side."""
        (ux, uy), (vx, vy) = self.pts[u], self.pts[v]
        dx, dy = vx - ux, vy - uy
        length = math.hypot(dx, dy)
        # Bulge upwards for sideways hops, sideways for up/down hops (always the same side)
        nx, ny = (-dy / length, dx / length)
        if ny > 0 or (abs(ny) < 1e-6 and nx < 0):
            nx, ny = -nx, -ny
        h = .45 * length
        prev = u
        for k in range(1, steps):
            f = k / steps
            bulge = 4 * f * (1 - f) * h                # parabola: 0 at the ends, h in the middle
            q = self._add((round(ux + dx * f + nx * bulge, 1), round(uy + dy * f + ny * bulge, 1)))
            self._link(prev, q)
            prev = q
        self._link(prev, v)

    def _add(self, p):
        self.pts.append(p); self.adj.append([]); return len(self.pts) - 1

    def _link(self, u, v):
        d = math.dist(self.pts[u], self.pts[v])
        self.adj[u].append((v, d)); self.adj[v].append((u, d))

    def dijkstra(self, src, no_back=None):
        """Shortest distances and back-pointers from one point to every other.
        `no_back`: a neighbour of src that may not be used as the first step (no U-turns)."""
        dist, prev, todo = {src: 0.0}, {}, [(0.0, src)]
        while todo:
            d, u = heapq.heappop(todo)
            if d > dist.get(u, 1e18):
                continue
            for v, w in self.adj[u]:
                if u == src and v == no_back:
                    continue
                if d + w < dist.get(v, 1e18):
                    dist[v], prev[v] = d + w, u
                    heapq.heappush(todo, (d + w, v))
        return dist, prev

    def path(self, a, b):
        """List of points from a to b along the shortest route."""
        _, prev = self.dijkstra(a)
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        return out[::-1]


class Track:
    """A looped list of graph points with distances, so a position in px maps to a point."""

    def __init__(self, g, ids):
        self.g, self.ids = g, ids
        self.cum = [0.0]
        for a, b in zip(ids, ids[1:] + ids[:1]):
            self.cum.append(self.cum[-1] + math.dist(g.pts[a], g.pts[b]))
        self.length = self.cum[-1]

    def index(self, pos):
        pos %= self.length
        lo, hi = 0, len(self.ids) - 1
        while lo < hi:  # last point at or before pos
            mid = (lo + hi + 1) // 2
            if self.cum[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def node(self, pos):
        return self.ids[self.index(pos)]

    def point(self, pos):
        """Exact (x, y) at a position, between graph points."""
        pos %= self.length
        i = self.index(pos)
        a, b = self.g.pts[self.ids[i]], self.g.pts[self.ids[(i + 1) % len(self.ids)]]
        seg = self.cum[i + 1] - self.cum[i]
        f = (pos - self.cum[i]) / seg if seg else 0
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def between(self, p0, p1):
        """Graph points passed when moving forward from position p0 to p1."""
        i, j, out = self.index(p0), self.index(p1), []
        while i != j:
            i = (i + 1) % len(self.ids)
            out.append(self.ids[i])
        return out

    def svg(self):
        return "M" + " L".join(f"{self.g.pts[i][0]},{self.g.pts[i][1]}" for i in self.ids) + " Z"


def lead_track(g):
    """The lead bunny's tour: a full lap of each card in turn, then on to the next card."""
    ids = []
    for k, loop in enumerate(g.loops):
        ids += loop
        nxt = g.loops[(k + 1) % len(g.loops)][0]
        if len(g.loops) > 1:
            ids += g.path(loop[0], nxt)[1:-1]
    return Track(g, ids)


def simulate(g, lead, cycle, babies, speed):
    """Run the hunt with smooth, constant-speed movement.
    The snake's route is a growing list of graph points ("committed"), and its head is at a
    continuous distance `s` along it. Returns the route, (time, s) keyframes, catch times,
    the starting s, and whether everything finished inside the cycle."""
    L = lead.length
    ghost_pos = lambda t: (LEAD_SPEED * t - TRAIL_GAP) % L       # where a trailing snake's head sits

    # Start: trailing the lead bunny, with enough of the lead's track behind as a lead-in
    start = ghost_pos(0.0)
    ptr = lead.index(start)
    committed = [lead.ids[(ptr - k) % len(lead.ids)] for k in range(60, -1, -1)]
    clen = [0.0]
    for u, v in zip(committed, committed[1:]):
        clen.append(clen[-1] + math.dist(g.pts[u], g.pts[v]))
    s = clen[-1] + (start - lead.cum[ptr])                       # head exactly on the ghost
    s0 = s

    def add(v):
        clen.append(clen[-1] + math.dist(g.pts[committed[-1]], g.pts[v])); committed.append(v)

    def head():
        """Exact (x, y) of the head, which may sit between the last points."""
        i = len(clen) - 1
        while i > 0 and clen[i - 1] > s:
            i -= 1
        if i == len(clen) - 1 and clen[i] <= s:
            return g.pts[committed[-1]]
        a, b = g.pts[committed[i - 1]], g.pts[committed[i]]
        f = (s - clen[i - 1]) / (clen[i] - clen[i - 1] or 1)
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def step_toward(goal):
        """Commit one more point on the shortest way to `goal`, never turning straight back."""
        last, before = committed[-1], committed[-2]
        if last == goal:
            return False
        dist, prev = g.dijkstra(last, no_back=before)
        if goal not in dist:                                     # only reachable by turning back
            dist, prev = g.dijkstra(last)
        v = goal
        while prev[v] != last:
            v = prev[v]
        add(v)
        return True

    baby_pos = lambda b, t: b["track"].point(b["u0"] + b["v"] * (t - b["born"]))
    baby_node = lambda b, t: b["track"].node(b["u0"] + b["v"] * (t - b["born"]))
    keys, alive, caught = [(0.0, s)], set(), {}
    target, chased = None, []          # current target, and (time, target) for every step
    mode, lead_ptr, fix, fix_left = "trail", ptr, 0.0, 0.0
    for n in range(1, int(round(cycle / DT)) + 1):
        t = n * DT
        for i, b in enumerate(babies):
            if b["born"] <= t and "track" not in b:
                # Born now: on a random card from the free ones farthest (by path) from the snake
                dist_now, _ = g.dijkstra(committed[-1])
                busy = {babies[j]["card"] for j in alive}
                choices = [c for c in range(len(g.loops)) if c not in busy] or list(range(len(g.loops)))
                choices.sort(key=lambda c: -dist_now.get(g.loops[c][0], 0))
                far = choices[:max(1, (len(choices) + 1) // 2)]
                card = far[int(b["pick"] * len(far)) % len(far)]
                loop = g.loops[card] if b["clockwise"] else g.loops[card][::-1]
                track = Track(g, loop)
                turns = max(1, round(cycle * b["speed"] / track.length))   # whole laps per cycle
                b.update(card=card, track=track, u0=b["start"] * track.length, v=turns * track.length / cycle)
                alive.add(i)
        if mode == "trail" and alive:                            # hunt once this round's babies are all born
            rnd = min(babies[i]["round"] for i in alive)
            if all(b["born"] <= t for b in babies if b["round"] == rnd):
                mode = "hunt"

        if mode == "trail":
            extra = 0.0
            if fix_left > 0:                                     # absorb any small offset gently
                extra = fix * DT / 1.5; fix_left -= DT
            s += LEAD_SPEED * DT + extra
            while clen[-1] < s + 1:                              # keep following the lead's track
                lead_ptr = (lead_ptr + 1) % len(lead.ids)
                add(lead.ids[lead_ptr])
        else:
            s += speed * DT
            while clen[-1] < s + 1:
                if alive:   # head for the nearest living baby (re-chosen at every point)
                    dist, _ = g.dijkstra(committed[-1], no_back=committed[-2])
                    target = min(alive, key=lambda i: dist.get(baby_node(babies[i], t), 1e18))
                    goal = baby_node(babies[target], t)
                else:       # all eaten: catch up with the lead bunny's ghost
                    goal = lead.node(ghost_pos(t) + 4)
                if not step_toward(goal):
                    s = min(s, clen[-1]); break
            hx, hy = head()
            for i in list(alive):
                bx, by = baby_pos(babies[i], t)
                if math.hypot(hx - bx, hy - by) < 10:            # caught!
                    caught[i] = t; alive.discard(i)
            if target not in alive:
                target = None
            if not alive and mode == "hunt":
                mode = "rejoin"
            if mode == "rejoin":
                gx, gy = lead.point(ghost_pos(t))
                if math.hypot(hx - gx, hy - gy) < speed * DT * 2 and committed[-1] in lead.ids:
                    # Back on the lead's track. A point can appear twice on the tour, so use the
                    # occurrence closest to the ghost, then trail, gently removing any small offset
                    gp = ghost_pos(t)
                    hits = [k for k, v in enumerate(lead.ids) if v == committed[-1]]
                    lead_ptr = min(hits, key=lambda k: abs((lead.cum[k] - gp + L / 2) % L - L / 2))
                    head_lead = lead.cum[lead_ptr] - (clen[-1] - s)
                    fix = (ghost_pos(t) - head_lead + L / 2) % L - L / 2
                    fix_left, mode = 1.5, "trail"
        keys.append((t, s))
        chased.append((t, target if mode == "hunt" else None))
    done = len(caught) == len(babies) and mode == "trail" and fix_left <= 0
    return committed, clen, keys, caught, s0, done, chased


def smooth(points, radius=7, closed=False):
    """Round off sharp turns in a polyline. Returns the new points and a table that maps
    distance along the old line to distance along the new one (for keeping timings in sync)."""
    n = len(points)
    seg = [math.dist(points[k], points[(k + 1) % n]) for k in range(n if closed else n - 1)]
    out, table, old_s, new_s = [], [], 0.0, 0.0

    def push(pt):
        nonlocal new_s
        if out:
            new_s += math.dist(out[-1], pt)
        out.append(pt)

    for k in range(n):
        p = points[k]
        has_prev = closed or k > 0
        has_next = closed or k < n - 1
        if has_prev and has_next:
            a, c = points[k - 1], points[(k + 1) % n]
            v1 = (p[0] - a[0], p[1] - a[1]); v2 = (c[0] - p[0], c[1] - p[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            turn = 0 if not (l1 and l2) else 1 - (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
            if turn > .08:                                   # a real corner: replace it by a curve
                r = min(radius, l1 / 2, l2 / 2)
                p_in = (p[0] - v1[0] / l1 * r, p[1] - v1[1] / l1 * r)
                p_out = (p[0] + v2[0] / l2 * r, p[1] + v2[1] / l2 * r)
                push(p_in); table.append((old_s - r, new_s))
                for j in range(1, 5):                         # quadratic curve through the corner
                    f = j / 5
                    push(((1 - f) ** 2 * p_in[0] + 2 * f * (1 - f) * p[0] + f * f * p_out[0],
                          (1 - f) ** 2 * p_in[1] + 2 * f * (1 - f) * p[1] + f * f * p_out[1]))
                push(p_out); table.append((old_s + r, new_s))
            else:
                push(p); table.append((old_s, new_s))
        else:
            push(p); table.append((old_s, new_s))
        if k < len(seg):
            old_s += seg[k]
    if closed:
        push(out[0]); table.append((old_s, new_s))
    return out, table


def remap(table, s_old):
    """Distance along the old line -> distance along the smoothed one."""
    lo, hi = 0, len(table) - 1
    if s_old <= table[0][0]:
        return table[0][1]
    if s_old >= table[-1][0]:
        return table[-1][1] + (s_old - table[-1][0])
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if table[mid][0] <= s_old:
            lo = mid
        else:
            hi = mid
    (a0, b0), (a1, b1) = table[lo], table[hi]
    return b0 + (b1 - b0) * ((s_old - a0) / (a1 - a0) if a1 > a0 else 0)


CYCLE = 120        # seconds before the animation loops
SPAWN_NEAR = 70    # px: when the snake gets this close to its target, a new bunny appears
MAX_BUNNIES = 3    # most bunnies on screen at once
HUNT_SPEED = 140   # px/s


def new_bunny(g, rng, born, snake_node, busy, cycle):
    """Create a bunny on a random card far (by path) from the snake, with random traits."""
    dist_now, _ = g.dijkstra(snake_node)
    choices = [c for c in range(len(g.loops)) if c not in busy] or list(range(len(g.loops)))
    choices.sort(key=lambda c: -dist_now.get(g.loops[c][0], 0))
    far = choices[:max(1, (len(choices) + 1) // 2)]
    card = rng.choice(far)
    clockwise = rng.random() < .5
    track = Track(g, g.loops[card] if clockwise else g.loops[card][::-1])
    turns = max(1, round(cycle * rng.uniform(85, 120) / track.length))   # whole laps per cycle
    return {"born": born, "card": card, "clockwise": clockwise, "track": track,
            "u0": rng.random() * track.length, "v": turns * track.length / cycle,
            "colour": rng.randrange(5), "caught": None, "warned": False, "copy_of": None}


def hunt(g, cycle, seed):
    """One cycle of the endless hunt, built so the end matches the start exactly.

    The snake starts at a chosen spot with one or two bunnies around. It always chases the
    nearest bunny; when it is about to catch one, a new bunny appears (sometimes two).
    Late in the cycle the starting bunnies reappear exactly where they began, the snake eats
    the remaining others, then glides back to its starting spot, arriving as the loop restarts.
    Returns None if this random day can't be made to fit (the caller tries another seed)."""
    rng = random.Random(seed)
    pos = lambda b, t: b["track"].point(b["u0"] + b["v"] * (t - b["born"]))
    node = lambda b, t: b["track"].node(b["u0"] + b["v"] * (t - b["born"]))

    # Start: the snake on a random card's border, heading along it; this lead-in is its body
    loop = g.loops[rng.randrange(len(g.loops))]
    k = rng.randrange(len(loop))
    tail = [loop[(k - j) % len(loop)] for j in range(40, -1, -1)]
    committed = list(tail)
    clen = [0.0]
    for u, v in zip(committed, committed[1:]):
        clen.append(clen[-1] + math.dist(g.pts[u], g.pts[v]))
    s = s0 = clen[-1]

    bunnies = []
    for _ in range(rng.choice([1, 2])):
        bunnies.append(new_bunny(g, rng, 0.0, committed[-1], {b["card"] for b in bunnies}, cycle))
    originals = list(range(len(bunnies)))

    def add(v):
        clen.append(clen[-1] + math.dist(g.pts[committed[-1]], g.pts[v])); committed.append(v)

    def head():
        i = len(clen) - 1
        while i > 0 and clen[i - 1] > s:
            i -= 1
        a, b = g.pts[committed[i - 1]], g.pts[committed[i]]
        seg = clen[i] - clen[i - 1]
        f = (s - clen[i - 1]) / seg if seg else 0
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    keys, chased, meals = [(0.0, s)], [], []
    endgame = homing = False
    home_speed = 0.0
    for n in range(1, int(round(cycle / DT)) + 1):
        t = n * DT
        alive = [i for i, b in enumerate(bunnies) if b["born"] <= t and b["caught"] is None]
        prey = [i for i in alive if bunnies[i]["copy_of"] is None]      # copies are never hunted
        if not homing and endgame and not prey:
            # Everything else eaten: glide back to the start, timed to arrive exactly at the loop
            dist, prev = g.dijkstra(committed[-1], no_back=committed[-2])
            if tail[0] not in dist:
                return None
            route = [tail[0]]
            while route[-1] != committed[-1]:
                route.append(prev[route[-1]])
            for v in route[::-1][1:] + tail[1:]:
                add(v)
            home_speed = (clen[-1] - s) / max(cycle - t + DT, 1e-6)
            if not 70 <= home_speed <= 260:
                return None
            homing = True
        if homing:
            s += home_speed * DT
            chased.append((t, None)); keys.append((t, s))
            continue
        if not prey:   # never leave the snake with nothing to chase
            bunnies.append(new_bunny(g, rng, t, committed[-1], {bunnies[j]["card"] for j in alive}, cycle))
            prey = alive = alive + [len(bunnies) - 1]
        s += HUNT_SPEED * DT
        target = None
        while clen[-1] < s + 1:
            dist, prev = g.dijkstra(committed[-1], no_back=committed[-2])
            target = min(prey, key=lambda i: dist.get(node(bunnies[i], t), 1e18))
            goal = node(bunnies[target], t)
            if goal == committed[-1]:
                s = min(s, clen[-1]); break
            if goal not in dist:
                dist, prev = g.dijkstra(committed[-1])
            v = goal
            while prev[v] != committed[-1]:
                v = prev[v]
            add(v)
        if target is None:
            dist, _ = g.dijkstra(committed[-1], no_back=committed[-2])
            target = min(prey, key=lambda i: dist.get(node(bunnies[i], t), 1e18))
        hx, hy = head()
        for i in prey:
            bx, by = pos(bunnies[i], t)
            gap_px = math.hypot(hx - bx, hy - by)
            if i == target and gap_px < SPAWN_NEAR and not bunnies[i]["warned"]:
                bunnies[i]["warned"] = True
                busy = {bunnies[j]["card"] for j in alive}
                if not endgame and t > .7 * cycle:
                    # Endgame: the starting bunnies reappear exactly where they were at t=0
                    endgame = True
                    for o in originals:
                        b0 = bunnies[o]
                        bunnies.append(dict(b0, born=t, u0=(b0["u0"] + b0["v"] * t) % b0["track"].length,
                                            caught=None, warned=False, copy_of=o))
                elif not endgame:
                    count = len(alive) - 1
                    extra = 1 + (rng.random() < .3 and count + 2 <= MAX_BUNNIES)
                    for _ in range(extra if count < MAX_BUNNIES else 0):
                        bunnies.append(new_bunny(g, rng, t, committed[-1], busy, cycle))
                        busy.add(bunnies[-1]["card"])
            if gap_px < 10:
                bunnies[i]["caught"] = t; meals.append((t, bunnies[i]["colour"]))
                if i in originals and t < 1:
                    return None
        chased.append((t, target)); keys.append((t, s))

    if not homing:
        return None
    # While gliding home, show "Eek!" on the bunny it will chase first when the loop restarts
    first = next((who for _, who in chased if who is not None), None)
    copy = next((j for j, b in enumerate(bunnies) if b["copy_of"] == first), None)
    chased = [(tt, copy if who is None and tt > cycle / 2 else who) for tt, who in chased]
    return {"committed": committed, "keys": keys, "bunnies": bunnies, "chased": chased, "meals": meals}


def compress(keys, tol=0.3):
    """Keep only the keyframes where the snake's speed changes."""
    out = [keys[0]]
    for k in range(1, len(keys) - 1):
        (t0, s0), (t1, s1), (t2, s2) = out[-1], keys[k], keys[k + 1]
        if abs(s1 - (s0 + (s2 - s0) * (t1 - t0) / (t2 - t0))) > tol:
            out.append(keys[k])
    out.append(keys[-1])
    return out

def bunny(t, colour=None):
    """A small bunny drawn around (0,0), facing right, in the given (main, dark) colour."""
    light = t["card"] == "#ffffff"
    if colour:
        fill, line = (colour[0], colour[1]) if light else (colour[0], "#0d1117")
    else:  # default: soft grey (light mode) or near-white (dark mode)
        fill, line = ("#afb8c1", "#59636e") if light else ("#e6edf3", "#0d1117")
    return (f'<g transform="scale(1.3)"><g class="hop" stroke="{line}" stroke-width=".7" fill="{fill}">'
            f'<ellipse cx="3.4" cy="-9" rx="1.4" ry="4" transform="rotate(-12 3.4 -9)"/>'   # back ear
            f'<ellipse cx="6.2" cy="-8.6" rx="1.4" ry="4" transform="rotate(14 6.2 -8.6)"/>'  # front ear
            f'<ellipse cx="-1" cy="0" rx="6.5" ry="4.8"/>'                                   # body
            f'<circle cx="5.2" cy="-3" r="3.4"/>'                                             # head
            f'<circle cx="-7.4" cy="-1" r="1.9"/>'                                            # tail
            f'<circle cx="6.4" cy="-3.4" r=".75" fill="{line}" stroke="none"/>'               # eye
            f'</g></g>')



# What the bunnies say. Add or change lines here; bubbles resize to fit the text.
SCARED = ["Ammoo!", "hiyoo!", "beraganiyoo!", "Help!", "Not today!", "Mommy!", "AAAA!", "Run!!", "Oh no!",
          "Why me?!", "Too young!", "Byeee!", "Not the face!"]
RELIEVED = ["hu hu!", "Phew!", "Missed me!", "Close one!", "Haha!", "Lucky!", "Bye snake!", "Too slow!"]
LINE_EVERY = 2.2   # seconds before a chased bunny shouts its next line


def signs(i, chased, cycle, kt, t):
    """Speech bubbles for baby i: "Eek!" while it is the snake's target, and "Phew!"
    for a moment when the snake switches to another bunny instead."""
    alert, relief = [], []                     # lists of (start, end) in seconds
    prev, start = None, None
    for now, who in chased + [(cycle, None)]:
        if who != prev:
            if prev == i:                      # stopped being the target
                alert.append((start, now))
                if who is not None:            # ...because the snake picked someone else: phew!
                    relief.append((now, min(now + 1.3, cycle)))
            if who == i:
                start = now
            prev = who

    def blink(spans):
        """Discrete on/off opacity animation for the given time spans."""
        times, vals = [0.0], ["0"]
        for a, b in spans:
            times += [a, b]; vals += ["1", "0"]
        return (f'<animate attributeName="opacity" dur="{cycle:.2f}s" repeatCount="indefinite" '
                f'calcMode="discrete" keyTimes="{kt(times + [cycle])}" values="{";".join(vals + ["0"])}"/>')

    def bubble(text, colour, spans):
        """A comic speech bubble above the bunny, sized to its text, shown only during `spans`."""
        x0, y0, h = 2, -48, 24
        width = round(len(text) * 8.8 + 18)
        return (f'<g opacity="0">{blink(spans)}'
                f'<rect x="{x0}" y="{y0}" width="{width}" height="{h}" rx="12" fill="{t["card"]}" stroke="{colour}" stroke-width="1.8"/>'
                f'<path d="M{x0 + 7},{y0 + h - .7} L{x0 + 4},{y0 + h + 7} L{x0 + 13},{y0 + h - .7} Z" fill="{t["card"]}" stroke="{colour}" stroke-width="1.4" stroke-linejoin="round"/>'
                f'<rect x="{x0 + 6}" y="{y0 + h - 2.2}" width="8" height="3" fill="{t["card"]}"/>'   # hides the seam
                f'<text x="{x0 + width / 2}" y="{y0 + 17}" text-anchor="middle" font-size="15" font-weight="800" fill="{colour}">{escape(text)}</text></g>')

    light = t["card"] == "#ffffff"
    red, green = ("#cf222e", "#1a7f37") if light else ("#ff7b72", "#3fb950")
    pick = random.Random(1000 + i)          # same lines in the light and dark images
    out = ""
    # Chased: a new panicked line every LINE_EVERY seconds, never the same twice in a row
    last = None
    for a_, b_ in alert:
        t0 = a_
        while t0 < b_:
            line = pick.choice([w for w in SCARED if w != last]); last = line
            out += bubble(line, red, [(t0, min(t0 + LINE_EVERY, b_))])
            t0 += LINE_EVERY
    # Abandoned by the snake: one cheeky line
    for span in relief:
        out += bubble(pick.choice(RELIEVED), green, [span])
    return out


_SIM_CACHE = {}


def chase(boxes, gap, t):
    """An endless hunt: the snake always chases the nearest bunny and eats it; whenever it is
    about to catch one, a new bunny appears somewhere else. A new random hunt every day."""
    g = Graph(boxes)
    cycle = CYCLE

    def kt(xs):
        """Seconds -> SMIL keyTimes: within 0..1, never decreasing, last one exactly 1
        (browsers ignore the whole animation if a value goes past 1)."""
        vals = [min(max(x / cycle, 0.0), 1.0) for x in xs]
        for k in range(1, len(vals)):
            vals[k] = max(vals[k], vals[k - 1])
        vals[-1] = 1.0
        return ";".join(f"{v:.4f}" for v in vals)

    key = tuple(boxes)
    if key not in _SIM_CACHE:   # same hunt for the light and dark images, simulated once
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        run = None
        for attempt in range(60):   # some random days don't fit neatly in a cycle: try the next
            run = hunt(g, cycle, f"{day}-{attempt}")
            if run:
                break
        _SIM_CACHE[key] = run
    run = _SIM_CACHE[key]
    committed, keys, babies, chased = run["committed"], run["keys"], run["bunnies"], run["chased"]
    chased = [(0.0, chased[0][1])] + chased      # first target is already marked at the very start
    pal = PALETTE["light" if t["card"] == "#ffffff" else "dark"]

    # Snake colour over time: it turns the colour of each bunny it eats. It starts in the
    # colour of the last bunny it ate, so the loop restarts without a colour jump.
    meals = run["meals"]
    first = meals[-1][1] if meals else 1
    # (a final entry at the end of the cycle holds the last colour until the loop restarts)
    col_times = [0.0] + [c for c, _ in meals] + [cycle]
    col_ids = [first] + [k for _, k in meals] + [meals[-1][1] if meals else first]
    caught = {i: b["caught"] for i, b in enumerate(babies) if b["caught"] is not None}

    def recolour(attr, shade):
        """Discrete animation switching `attr` to the snake's current colour (0=main, 1=dark)."""
        return (f'<animate attributeName="{attr}" dur="{cycle:.2f}s" repeatCount="indefinite" calcMode="discrete" '
                f'keyTimes="{kt(col_times)}" values="{";".join(pal[k][shade] for k in col_ids)}"/>')

    # Snake path = everything it travels (plus the lead-in), with corners rounded off;
    # every keyframe is moved onto the smoothed path so head, body and timing stay matched
    pts, table = smooth([g.pts[i] for i in committed])
    keys = compress([(kt_, remap(table, sv)) for kt_, sv in keys])
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    times = kt([k for k, _ in keys])
    body = f'<defs><path id="snk" d="{path}"/></defs><g fill="none" stroke-linecap="round" stroke-linejoin="round">'

    def segment(length, width, shade, dash=None, alpha=1):
        """A piece of body `length` px long ending at the head (offset = length - s),
        coloured with the snake's current colour (shade 0 = main, 1 = darker bands)."""
        offs = ";".join(f"{length - sv:.1f}" for _, sv in keys)
        pattern = dash or f"{length} {total + TAIL:.1f}"
        return (f'<use href="#snk" stroke="{pal[first][shade]}" stroke-width="{width}" opacity="{alpha}" stroke-dasharray="{pattern}">'
                f'<animate attributeName="stroke-dashoffset" dur="{cycle:.2f}s" repeatCount="indefinite" '
                f'calcMode="linear" keyTimes="{times}" values="{offs}"/>{recolour("stroke", shade)}</use>')

    # Body tapers towards the tail: thin tip, then thicker, then full width near the head
    for length, width in [(TAIL, 2.5), (TAIL - 18, 4), (TAIL - 36, 5.5), (TAIL - 54, 7), (TAIL - 72, 8.5), (TAIL - 92, 10)]:
        body += segment(length, width, 0)
    # Scale pattern: short light stripes along the thick part, moving with the snake
    stripes = " ".join(["4 7"] * int((TAIL - 100) / 11)) + f" 0 {total + TAIL:.1f}"
    body += segment(TAIL - 100, 10, 1, dash=stripes, alpha=.55)
    body += "</g>"

    # Head: faces the way it moves (rotate="auto"), with eyes and a flicking forked tongue
    motion = (f'<animateMotion dur="{cycle:.2f}s" repeatCount="indefinite" calcMode="linear" rotate="auto" '
              f'keyTimes="{times}" keyPoints="{";".join(f"{sv / total:.5f}" for _, sv in keys)}">'
              f'<mpath href="#snk"/></animateMotion>')
    s_times, s_vals = [0.0], ["1"]
    for c in sorted(caught.values()):                             # gulp: head swells briefly
        s_times += [c - .05, c + .15, c + .5]; s_vals += ["1", "1.45", "1"]
    s_times.append(cycle); s_vals.append("1")
    gulp = (f'<animateTransform attributeName="transform" type="scale" dur="{cycle:.2f}s" repeatCount="indefinite" '
            f'keyTimes="{kt(s_times)}" values="{";".join(s_vals)}"/>')
    head = (f'<g>{motion}<g>{gulp}'
            f'<path class="tongue" d="M9,0 L16,0 M16,0 L19.5,-2.6 M16,0 L19.5,2.6" stroke="#e5534b" stroke-width="1.6" stroke-linecap="round"/>'
            f'<ellipse cx="1.5" cy="0" rx="9.5" ry="7.2" fill="{pal[first][0]}">{recolour("fill", 0)}</ellipse>'
            f'<circle cx="4.5" cy="-3.6" r="2.3" fill="#ffffff"/><circle cx="4.5" cy="3.6" r="2.3" fill="#ffffff"/>'
            f'<circle cx="5.3" cy="-3.6" r="1.15" fill="#1f2328"/><circle cx="5.3" cy="3.6" r="1.15" fill="#1f2328"/>'
            f'</g></g>')

    # Bunnies: each runs laps of its card while alive (starting ones are there from t=0;
    # their end-of-cycle copies stay until the loop restarts, so the hand-over is invisible)
    runners = ""
    for i, b in enumerate(babies):
        run_s = b["track"].length / b["v"]
        begin = b["born"] - (b["u0"] / b["track"].length) * run_s
        begin -= math.ceil(begin / run_s) * run_s                  # already running at t=0
        gone = b["caught"] if b["caught"] is not None else cycle
        if b["born"] <= 0:          # starting bunny: visible from the very start
            times_, vals = [0, gone, gone + .01, cycle], "1;1;0;0"
        elif b["caught"] is None:   # still running when the loop restarts
            times_, vals = [0, b["born"], b["born"] + .3, cycle], "0;0;1;1"
        else:
            times_, vals = [0, b["born"], b["born"] + .3, gone, gone + .01, cycle], "0;0;1;1;0;0"
        runners += (f'<g><animateMotion dur="{run_s:.3f}s" repeatCount="indefinite" begin="{begin:.3f}s" '
                    f'path="{b["track"].svg()}"/><g><animateTransform attributeName="transform" type="scale" '
                    f'dur="{cycle:.2f}s" repeatCount="indefinite" keyTimes="{kt(times_)}" values="{vals}"/>'
                    f'{bunny(t, pal[b["colour"]])}{signs(i, chased, cycle, kt, t)}</g></g>')
    return body + runners + head

def projects_svg(projects, t):
    """Grid of project cards, styled like GitHub's pinned repos. Grows with the repo count."""
    cols, cw, ch, gap, pad = 2, 418, 118, 18, 58
    rows = max(1, math.ceil(len(projects) / cols))
    w = cols * cw + (cols - 1) * gap + pad * 2
    h = rows * ch + (rows - 1) * gap + pad * 2
    cards, boxes = [], []
    for i, r in enumerate(projects):
        x = pad + (i % cols) * (cw + gap)
        y = pad + (i // cols) * (ch + gap)
        boxes.append((x + 0.5, y + 0.5, cw - 1, ch - 1))
        name = DISPLAY_NAMES.get(r["name"], r["name"])
        desc = DESCRIPTIONS.get(r["name"]) or r.get("description") or "No description yet."
        line1, *rest = wrap(desc, 56)
        line2 = rest[0] if rest else ""
        lang = r.get("language")
        stars = r.get("stargazers_count", 0)
        updated = _date(r["pushed_at"]).strftime("Updated %b %Y")
        tag = ('<rect x="{x}" y="18" width="62" height="20" rx="10" fill="{c}"/>'
               '<text x="{tx}" y="32" text-anchor="middle" font-size="11" fill="{a}">Featured</text>'
               ).format(x=cw - 80, tx=cw - 49, c=t["chip"], a=t["accent"]) if r["name"] in FEATURED else ""
        meta_x = 20
        meta = ""
        if lang:  # language dot and name
            meta += (f'<circle cx="{meta_x + 6}" cy="{ch - 22}" r="6" fill="{LANG_COLORS.get(lang, t["muted"])}"/>'
                     f'<text x="{meta_x + 18}" y="{ch - 18}" font-size="12" fill="{t["muted"]}">{escape(lang)}</text>')
            meta_x += 26 + len(lang) * 7.5
        if stars:  # star count only when there are stars
            meta += f'<text x="{meta_x + 8}" y="{ch - 18}" font-size="12" fill="{t["muted"]}">★ {stars}</text>'
            meta_x += 46
        meta += f'<text x="{cw - 20}" y="{ch - 18}" text-anchor="end" font-size="12" fill="{t["muted"]}">{updated}</text>'
        cards.append(f"""
<g class="card" style="animation-delay:{0.06 * i:.2f}s" transform="translate({x},{y})">
  <rect x="0.5" y="0.5" width="{cw-1}" height="{ch-1}" rx="10" fill="{t['card']}" stroke="{t['border']}"/>
  <text x="20" y="33" font-size="15.5" font-weight="600" fill="{t['accent']}">{escape(name)}</text>
  {tag}
  <text x="20" y="58" font-size="12.5" fill="{t['muted']}">{line1}</text>
  <text x="20" y="76" font-size="12.5" fill="{t['muted']}">{line2}</text>
  {meta}
</g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{len(projects)} projects">
<!-- Project cards, one per public repo; regenerated daily by scripts/profile.py -->
<style>
  text {{ font-family: {FONT}; }}
  /* Cards fade in one after another, once */
  .card {{ opacity: 0; animation: in .45s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  /* Bunny hops up and down while it runs */
  .hop {{ animation: hop .32s ease-in-out infinite alternate; }}
  @keyframes hop {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-4px); }} }}
  /* Snake's tongue flicks out now and then */
  .tongue {{ animation: flick 1.6s steps(1) infinite; }}
  @keyframes flick {{ 0% {{ opacity: 0; }} 70% {{ opacity: 1; }} 85% {{ opacity: 0; }} 92% {{ opacity: 1; }} }}
</style>
{''.join(cards)}
<!-- One snake chasing one bunny around every project -->
{chase(boxes, gap, t) if boxes else ''}
</svg>
"""


def readme_table(projects):
    """Markdown table of clickable project links (SVG cards can't hold links)."""
    rows = ["| Project | Description | Language |", "|---|---|---|"]
    for r in projects:
        name = DISPLAY_NAMES.get(r["name"], r["name"])
        desc = DESCRIPTIONS.get(r["name"]) or r.get("description") or ""
        rows.append(f"| [**{name}**]({r['html_url']}) | {desc} | {r.get('language') or ''} |")
    return "\n".join(rows)


def update_readme(projects, path="README.md"):
    """Replace the text between the PROJECTS markers, leaving the rest untouched."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    new = re.sub(r"(<!-- PROJECTS:START -->).*?(<!-- PROJECTS:END -->)",
                 lambda m: f"{m.group(1)}\n{readme_table(projects)}\n{m.group(2)}", text, flags=re.S)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)


def main():
    if "--sample" in sys.argv:  # local testing with a saved list of repos
        with open(sys.argv[sys.argv.index("--sample") + 1], encoding="utf-8") as f:
            repos = json.load(f)
    else:
        repos = fetch_repos()
    projects = pick_projects(repos)
    os.makedirs("assets", exist_ok=True)
    for mode, theme in THEMES.items():  # write a light and a dark version of each image
        with open(f"assets/header-{mode}.svg", "w", encoding="utf-8") as f:
            f.write(header_svg(projects, theme))
        with open(f"assets/projects-{mode}.svg", "w", encoding="utf-8") as f:
            f.write(projects_svg(projects, theme))
    update_readme(projects)
    print(f"Built profile for {len(projects)} projects")


if __name__ == "__main__":
    main()
