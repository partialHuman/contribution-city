"""The ``pixel-art`` illustration style: a retro pixel-art scene around the contribution city.

The scene is drawn into a small indexed raster (400 x 227 logical pixels) and written as one
``<path>`` per colour, so the SVG stays crisp at any size and needs no scripts, images or
external resources. Contribution data decides what is built: one building per day with
contributions, its height from the configured height preset and mode, its footprint from the
layout, its colour from the activity level, and the share of lit windows from the count. Days
without contributions stay on the map as flat lots.

The mountains are shaped by the monthly contribution totals, and the busiest day is the landmark
tower. Everything is deterministic: integer pseudo-random numbers seeded from the date, and plain
arithmetic only (no trigonometry), so the output is identical on every platform.
"""

from __future__ import annotations

import colorsys
import math
import zlib
from html import escape
from typing import TYPE_CHECKING, Any

from contribution_city.renderer.svg import _luminance, _mix, _shade

if TYPE_CHECKING:  # pragma: no cover
    from contribution_city.models import ContributionDataSet
    from contribution_city.renderer.svg import CityRenderer

LW, LH = 400, 227  # logical raster size; 3 x = the default 1200 x 680 canvas
HORIZON = 112
U = (6.0, -1.5)  # one week/column step on the oblique lattice (logical pixels)
V = (6.0, 2.5)  # one row step
SHRINK = 0.84  # building footprint inside its cell
SLOPE = U[1] / U[0]  # slope of the week axis: the shoreline follows it
LANDMARK_BOOST = 1.18  # the busiest day is drawn this much taller
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
# Offsets (dx, dy) of the points checked around a bush before it is placed (an ellipse)
RING = ((9, 0), (6, 4), (0, 5), (-6, 4), (-9, 0), (-6, -4), (0, -5), (6, -4))
SHORE_WOBBLE = (
    0.0,
    2.0,
    3.0,
    1.0,
    -1.0,
    -3.0,
    -2.0,
    0.0,
    2.0,
    1.0,
    -2.0,
    -3.0,
    -1.0,
    1.0,
    3.0,
    2.0,
)


class Lcg:
    """Integer pseudo-random numbers seeded from a stable hash (never Python's salted hash())."""

    def __init__(self, key: str, salt: int = 0) -> None:
        self.s = (zlib.crc32(key.encode()) ^ (salt * 2654435761)) & 0x7FFFFFFF

    def next(self, n: int) -> int:
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.s >> 8) % n


class Raster:
    """A grid of colour strings (``None`` = transparent)."""

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.px: list[list[str | None]] = [[None] * w for _ in range(h)]

    def put(self, x: int, y: int, c: str | None) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def get(self, x: int, y: int) -> str | None:
        return self.px[y][x]

    def fill_poly(self, pts: list[tuple[float, float]], c: str) -> None:
        ys = [p[1] for p in pts]
        y0, y1 = max(0, math.floor(min(ys))), min(self.h - 1, math.ceil(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc, xs = y + 0.5, []
            for i in range(n):
                (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % n]
                if ya != yb and (ya <= yc < yb or yb <= yc < ya):
                    xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(math.ceil(xs[i] - 0.5), math.floor(xs[i + 1] - 0.5) + 1):
                    self.put(x, y, c)

    def line(self, x0: float, y0: float, x1: float, y1: float, c: str) -> None:
        a, b, e, f = round(x0), round(y0), round(x1), round(y1)
        dx, dy = abs(e - a), -abs(f - b)
        sx, sy = (1 if a < e else -1), (1 if b < f else -1)
        err = dx + dy
        while True:
            self.put(a, b, c)
            if a == e and b == f:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                a += sx
            if e2 <= dx:
                err += dx
                b += sy


def _dither(x: int, y: int, t: float, a: str, b: str) -> str:
    return b if t > (BAYER[y % 4][x % 4] + 0.5) / 16 else a


def _smooth(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


# --------------------------------------------------------------------------- palette


def build_palette(theme: Any) -> dict[str, Any]:
    """Every colour of the scene, mixed from the theme (no colour is hard-coded here, except white)."""
    t = theme
    sky = [
        t.bg_top,
        _mix(t.bg_top, t.bg_bottom, 0.6),
        t.bg_bottom,
        _mix(t.bg_bottom, t.text_accent, 0.22),
        _mix(t.bg_bottom, t.text_accent, 0.42),
    ]
    far = _mix(sky[3], t.ground_tile_fill, 0.45)
    near = _mix(sky[2], t.ground_tile_fill, 0.7)
    bush = _mix(near, t.levels[1].left_face, 0.45)
    p: dict[str, Any] = {
        "t": t,
        "sky": sky,
        "sun": _mix(t.text_primary, t.text_accent, 0.15),
        "far": far,
        "far_hi": _mix(far, sky[4], 0.35),
        "near": near,
        "near_hi": _mix(near, sky[3], 0.3),
        "water": _mix(sky[2], t.platform_grid, 0.55),
        "water_hi": _mix(sky[3], t.text_secondary, 0.3),
        "bridge": t.levels[4].roof,
        "bridge_dk": _shade(t.levels[4].roof, 0.6),
        "outline": _shade(t.bg_top, 0.5),
        "land": _mix(t.ground_tile_fill, t.platform_grid, 0.35),
        "land_dk": _mix(t.ground_tile_fill, t.bg_top, 0.5),
        "bush": bush,
        "bush_dk": _shade(bush, 0.65),
        "bush_hi": _mix(bush, t.text_secondary, 0.3),
        "road": _mix(t.ground_tile_fill, t.text_secondary, 0.18),
        "road_ln": _mix(t.text_secondary, t.text_primary, 0.2),
        "lot": _mix(t.ground_tile_fill, t.platform_grid, 0.6),
    }
    light = _luminance(t.bg_top) > 0.5
    dawn = False
    if light:
        # A light theme gets an "early morning" scene when its accent is warm (gold, orange);
        # otherwise only the sun is made pale, so it does not vanish into the light sky.
        g_hex = t.levels[4].roof
        hue = colorsys.rgb_to_hsv(*(int(g_hex[i : i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360
        dawn = 20 <= hue <= 65
        if not dawn:
            p["sun"] = _mix(t.text_accent, "#FFFFFF", 0.5)
    if dawn:
        blue, gold, white = t.levels[2].roof, t.levels[4].roof, "#FFFFFF"
        p["sky"] = [
            _mix(blue, white, 0.55),
            _mix(blue, white, 0.72),
            _mix(_mix(blue, gold, 0.3), white, 0.62),
            _mix(gold, white, 0.6),
            _mix(gold, white, 0.42),
        ]
        sk = p["sky"]
        p["sun"] = _mix(gold, white, 0.3)
        p["far"] = _mix(sk[2], blue, 0.35)
        p["far_hi"] = _mix(p["far"], sk[4], 0.35)
        p["near"] = _mix(t.levels[2].left_face, sk[2], 0.45)
        p["near_hi"] = _mix(p["near"], sk[3], 0.35)
        p["water"] = _mix(sk[3], blue, 0.45)
        p["water_hi"] = _mix(sk[4], white, 0.5)
        p["land"] = _mix(t.platform_grid, blue, 0.25)
        p["land_dk"] = _mix(p["land"], t.levels[2].right_face, 0.35)
        p["bush"] = _mix(p["land_dk"], p["near"], 0.5)
        p["bush_dk"] = _shade(p["bush"], 0.65)
        p["bush_hi"] = _mix(p["bush"], sk[4], 0.4)
        p["road"] = _mix(p["land_dk"], t.bg_top, 0.4)
        p["lot"] = _mix(p["land"], white, 0.3)
    p["dawn"] = dawn
    p["bridge_hi"] = _mix(p["bridge"], p["sun"], 0.45)
    p["foam"] = _mix(p["water_hi"], p["sun"], 0.55)
    return p


# --------------------------------------------------------------------------- scenery


def _monthly(dataset: ContributionDataSet) -> list[float]:
    """Contribution totals per calendar month, scaled to 0..1 (they shape the mountains)."""
    totals = [0] * 12
    for d in dataset.days:
        totals[int(d.date[5:7]) - 1] += d.count
    top = max(totals) or 1
    return [v / top for v in totals]


def _ridge_y(x: int, vals: list[float], shift: int, base: float, amp: float) -> float:
    pos = x / (LW - 1) * 11
    i = int(pos)
    f = _smooth(pos - i)
    a, b = vals[(i + shift) % 12], vals[(min(11, i + 1) + shift) % 12]
    return base - amp * (a * (1 - f) + b * f)


def _shore_wobble(x: int) -> float:
    pos = x / 9.0
    i = int(pos)
    f = _smooth(pos - i)
    return SHORE_WOBBLE[i % 16] * (1 - f) + SHORE_WOBBLE[(i + 1) % 16] * f


def _draw_sky(r: Raster, p: dict[str, Any], transparent: bool) -> None:
    if transparent:
        return
    for y in range(HORIZON + 20):
        pos = min(3.999, y / HORIZON * 4)
        i, f = int(pos), pos - int(pos)
        for x in range(LW):
            r.put(x, y, _dither(x, y, f, p["sky"][i], p["sky"][i + 1]))


def _draw_sun(r: Raster, p: dict[str, Any]) -> None:
    sx, sy = 205, (76 if p["dawn"] else 38)  # at dawn the sun sits low, partly behind the ridge
    for y in range(sy - 34, sy + 35):
        for x in range(sx - 34, sx + 35):
            d2 = (x - sx) ** 2 + (y - sy) ** 2
            if d2 <= 169:
                r.put(x, y, p["sun"])
            elif d2 < 1089 and 0 <= y < LH and 0 <= x < LW:
                base = r.get(x, y)
                if base is not None:
                    t = (1 - (math.sqrt(d2) - 13) / 20) * 0.5
                    r.put(x, y, _dither(x, y, t, base, _mix(base, p["sun"], 0.3)))


def _draw_ridges(r: Raster, p: dict[str, Any], vals: list[float]) -> None:
    for shift, base, amp, c, hi in (
        (0, 86, 30, p["far"], p["far_hi"]),
        (5, 100, 22, p["near"], p["near_hi"]),
    ):
        for x in range(LW):
            top_y = round(_ridge_y(x, vals, shift, base, amp))
            for y in range(top_y, HORIZON + 22):
                r.put(x, y, _dither(x, y, max(0.0, 0.6 - (y - top_y) / 14), c, hi))
            r.put(x, top_y, p["outline"])


def _draw_water(r: Raster, p: dict[str, Any]) -> None:
    for y in range(HORIZON, LH):
        for x in range(LW):
            r.put(x, y, p["water"])
    for y in range(HORIZON + 1, LH, 3):
        rng = Lcg("water", y)
        for _ in range(7):
            x0, ln = rng.next(LW), 6 + rng.next(18)
            for x in range(x0, min(LW, x0 + ln)):
                r.put(x, y, p["water_hi"])


def _draw_tower(
    r: Raster, p: dict[str, Any], tx: int, base_y: float, h: int, leg: int, gap: int
) -> None:
    """Portal tower: two legs, cross beams, X braces, cap, finial, foam at the foot."""
    top = round(base_y - h)
    half = (2 * leg + gap) / 2
    xl = round(tx - half)
    xr = xl + leg + gap
    foot = round(base_y) + 9
    out, br, dk, hi = p["outline"], p["bridge"], p["bridge_dk"], p["bridge_hi"]
    for y in range(top, foot):
        for lx in (xl, xr):
            for i in range(leg):
                r.put(lx + i, y, br)
            r.put(lx - 1, y, out)
            r.put(lx + leg, y, out)
            r.put(lx, y, hi)
    beams = [top + 1]
    y = top + 14
    while y < base_y - 6:
        beams.append(y)
        y += 12
    beams.append(round(base_y) - 3)
    for b0, b1 in zip(beams, beams[1:], strict=False):
        r.line(xl + leg, b0 + 2, xr - 1, b1 - 1, dk)
        r.line(xr - 1, b0 + 2, xl + leg, b1 - 1, dk)
    for by in beams:
        for x in range(xl - 1, xr + leg + 1):
            r.put(x, by - 1, out)
            r.put(x, by, br)
            r.put(x, by + 1, dk)
    for x in range(xl - 1, xr + leg + 1):
        r.put(x, top - 1, out)
        r.put(x, top - 2, hi)
        r.put(x, top - 3, out)
    for i in range(1, 4):
        r.put(round(tx), top - 3 - i, out)
    wet = {p["water"], p["water_hi"]}
    for dx in range(-int(half) - 7, int(half) + 8):  # foam, only where the tower stands in water
        for dy, reach in ((0, 99), (1, half + 4)):
            px, py = round(tx) + dx, foot + dy
            if abs(dx) < reach and 0 <= px < r.w and 0 <= py < r.h and r.get(px, py) in wet:
                r.put(px, py, p["foam"])


def _draw_bridge(r: Raster, p: dict[str, Any]) -> None:
    """Suspension bridge: tower portals, catenary cables, suspenders; the far end ends in a mountain."""

    def deck(x: float) -> float:
        return 155.0 - 0.1819 * (x - 2.5)

    x_end = 342
    t1, t2 = 112, 290
    h1, h2 = 66, 50  # the far tower is smaller (perspective)
    _draw_tower(r, p, t1, deck(t1), h1, 3, 4)
    _draw_tower(r, p, t2, deck(t2), h2, 2, 3)
    top1, top2 = deck(t1) - h1, deck(t2) - h2

    def cable(xa: int, ya: int, xb: int, yb: int, sag: float) -> list[tuple[int, int]]:
        pts = []
        for x in range(xa, xb + 1):
            u = (x - xa) / max(1, xb - xa)
            pts.append((x, round(ya + (yb - ya) * u + sag * 4 * u * (1 - u))))
        return pts

    main_sag = deck((t1 + t2) / 2) - 7 - (top1 + top2) / 2  # nearly touches the deck at midspan
    spans = (
        cable(0, round(deck(0)) - 6, t1, round(top1), 9),
        cable(t1, round(top1), t2, round(top2), main_sag),
        cable(t2, round(top2), x_end, round(deck(x_end)) - 6, 4),
    )
    out = p["outline"]
    for seg in spans:  # suspenders first (behind the cable), every 3 px
        for x, y in seg:
            if x % 3 == 0 and y < round(deck(x)) - 3:
                for yy in range(y + 2, round(deck(x)) - 1):
                    r.put(x, yy, out)
    for seg in spans:
        for x, y in seg:
            r.put(x, y, out)
            r.put(x, y + 1, out)
            r.put(x, y - 1, p["bridge_dk"])
    for x in range(0, x_end + 1):  # deck: lit stripe on top, structure and underside below
        yd = round(deck(x))
        r.put(x, yd - 1, p["bridge_hi"])
        r.put(x, yd, p["bridge"])
        r.put(x, yd + 1, p["bridge_dk"])
        r.put(x, yd + 2, out)
    # Headland: a mountain in front of the far end. Its top starts just under the deck and climbs
    # above it, so the deck, the side span and the far tower foot disappear into the mountain.
    for x in range(270, LW):
        if x <= x_end:
            u = min(1.0, max(0.0, (x - 270) / (x_end - 270)))
            yh = round(deck(x) + 8 - 22 * (u * u * (3 - 2 * u)))
        else:
            yh = round(deck(x_end) - 14 - (x - x_end) * 0.05)
        for y in range(yh, HORIZON):
            r.put(x, y, _dither(x, y, max(0.0, 0.6 - (y - yh) / 14), p["near"], p["near_hi"]))
        if yh < HORIZON:
            r.put(x, yh, out)


# --------------------------------------------------------------------------- bushes


def _bush_mass(
    r: Raster, p: dict[str, Any], cx: float, cy: float, w: float, h: float, rng: Lcg
) -> None:
    """Fluffy bush: overlapping lobes, one outline around the union, inner clump arcs, shaded."""
    n = 3 + rng.next(3)
    lobes = []
    for i in range(n):
        fx = i / max(1, n - 1) - 0.5
        rad = h * (0.45 + rng.next(35) / 100)
        lobes.append(
            (
                cx + fx * w + rng.next(5) - 2,
                cy - h * 0.25 * (1 - abs(fx) * 1.4) + rng.next(5) - 2,
                rad,
            )
        )
    lobes.sort(key=lambda lb: lb[1])
    mask: dict[tuple[int, int], str] = {}
    for x, y, rad in lobes:
        for yy in range(math.floor(y - rad), math.ceil(y + rad) + 1):
            for xx in range(math.floor(x - rad), math.ceil(x + rad) + 1):
                if (xx - x) ** 2 + (yy - y) ** 2 <= rad * rad:
                    t = (yy - (y - rad)) / (2 * rad)
                    c = _dither(xx, yy, t, p["bush"], p["bush_dk"])
                    if t < 0.28 and xx < x + rad * 0.3 and (xx + yy) % 2 == 0:
                        c = p["bush_hi"]
                    mask[(xx, yy)] = c
    for x, y, rad in lobes:  # inner clump arcs: the upper rim of every lobe
        lo, hi = (rad - 0.6) ** 2, (rad + 0.6) ** 2
        for yy in range(math.floor(y - rad - 1), math.ceil(y) + 1):
            for xx in range(math.floor(x - rad - 1), math.ceil(x + rad + 1) + 1):
                if lo <= (xx - x) ** 2 + (yy - y) ** 2 <= hi and (xx, yy) in mask:
                    mask[(xx, yy)] = p["bush_dk"]
    for (xx, yy), c in mask.items():
        edge = any((xx + dx, yy + dy) not in mask for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        r.put(xx, yy, p["outline"] if edge else c)


def _free_land(r: Raster, p: dict[str, Any], pts: list[tuple[int, int]]) -> bool:
    ok = {p["land"], p["land_dk"], p["bush"], p["bush_dk"], p["bush_hi"]}
    return all(not (0 <= x < r.w and 0 <= y < r.h) or r.get(x, y) in ok for x, y in pts)


def _scatter_right(r: Raster, p: dict[str, Any], x0: int, y0: int, y1: int, rng: Lcg) -> None:
    """Bush masses on the empty land to the right of the city, back to front."""
    for y in range(y0, y1, 9):
        for x in range(x0, r.w, 12):
            cx, cy = x + rng.next(7) - 3, y + rng.next(5) - 2
            if rng.next(100) < 35 or not (0 <= cx < r.w and 0 <= cy < r.h):
                continue
            pts = [(cx, cy)] + [(cx + dx, cy + dy) for dx, dy in RING]
            if all(0 <= px < r.w and 0 <= py < r.h for px, py in pts) and _free_land(r, p, pts):
                _bush_mass(r, p, cx, cy, 20 + rng.next(14), 9 + rng.next(7), rng)


def _scatter_front(
    r: Raster, p: dict[str, Any], placed: list[tuple[float, float]], x_min: float, rng: Lcg
) -> None:
    """Bush masses on the empty land below the front edge of the city, above the road."""
    front: dict[int, float] = {}
    for cx, cy in placed:
        b = int(cx // 4)
        front[b] = max(front.get(b, -999.0), cy)

    def y_front(x: float) -> float | None:
        b = int(x // 4)
        vals = [front[k] for k in (b - 1, b, b + 1) if k in front]
        return max(vals) if vals else None

    def road_y(x: float) -> float:  # upper edge of the road
        return 227 - 0.4085 * (x - 236)

    for y in range(150, r.h + 6, 7):
        for x in range(int(x_min), r.w, 11):
            cx, cy = x + rng.next(7) - 3, y + rng.next(5) - 2
            yf = y_front(cx)
            if yf is None or cy < yf + 14 or cy > road_y(cx) + 4 or rng.next(100) < 38:
                continue
            pts = [(cx, cy)] + [(cx + dx, cy + dy) for dx, dy in RING]
            if _free_land(r, p, pts):
                k = 0.8 + 0.5 * max(0.0, (cy - 150) / 77)  # bigger towards the viewer
                _bush_mass(r, p, cx, cy, (22 + rng.next(16)) * k, (10 + rng.next(7)) * k, rng)


# --------------------------------------------------------------------------- city


def _corners(u: tuple[float, float], v: tuple[float, float]) -> tuple[tuple[float, float], ...]:
    """Footprint corners (left, top, right, bottom) relative to the cell centre."""
    hu = (u[0] * SHRINK / 2, u[1] * SHRINK / 2)
    hv = (v[0] * SHRINK / 2, v[1] * SHRINK / 2)
    return (
        (-hu[0] - hv[0], -hu[1] - hv[1]),
        (hu[0] - hv[0], hu[1] - hv[1]),
        (hu[0] + hv[0], hu[1] + hv[1]),
        (-hu[0] + hv[0], -hu[1] + hv[1]),
    )


def _draw_block(
    r: Raster,
    p: dict[str, Any],
    cx: float,
    cy: float,
    corners: tuple[tuple[float, float], ...],
    hp: int,
    level: int,
    count: int,
    rng: Lcg,
    landmark: bool,
    windows: bool,
) -> None:
    a, b, c, d = ((cx + q[0], cy + q[1]) for q in corners)

    def up(q: tuple[float, float]) -> tuple[float, float]:
        return (q[0], q[1] - hp)

    pal = p["t"].get_level_palette(level)
    out, inner = p["outline"], _shade(pal.left_face, 0.55)
    r.fill_poly([up(a), up(d), d, a], pal.left_face)
    r.fill_poly([up(d), up(c), c, d], pal.right_face)
    r.fill_poly([up(a), up(b), up(c), up(d)], pal.roof)
    if windows and hp >= 7 and (c[0] - a[0]) >= 6:
        lit_share = 18 + min(60, count * 4)
        for p0, p1 in ((a, d), (d, c)):
            xa, xb = sorted((p0[0], p1[0]))
            for x in range(math.ceil(xa) + 2, math.floor(xb) - 1, 3):
                t = (x - p0[0]) / (p1[0] - p0[0])
                yg = p0[1] + t * (p1[1] - p0[1])
                k = 0
                while round(yg - 5 - k * 4) > yg - hp + 2:
                    col = pal.window_lit if rng.next(100) < lit_share else pal.window_dim
                    yw = round(yg - 5 - k * 4)
                    r.put(x, yw, col)
                    r.put(x, yw + 1, col)
                    k += 1
    quad = [up(a), up(b), up(c), up(d)]
    for i in range(4):
        r.line(*quad[i], *quad[(i + 1) % 4], out)
    r.line(*up(a), *a, out)
    r.line(*up(c), *c, out)
    r.line(*a, *d, out)
    r.line(*d, *c, out)
    r.line(*up(d), *d, inner)
    if level >= 3 or landmark:  # rooftop beacon, longer on the landmark
        for i in range(6 if landmark else 2):
            r.put(round(cx), round(cy - hp) - 1 - i, p["bridge"] if landmark else pal.antenna_glow)


def _num(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _emit_paths(r: Raster) -> list[str]:
    """One ``<path>`` per colour; equal runs on consecutive rows are merged into rectangles."""
    rects: dict[str, list[tuple[int, int, int, int]]] = {}
    open_: dict[tuple[str, int, int], int] = {}
    for y in range(r.h + 1):
        runs: set[tuple[str, int, int]] = set()
        if y < r.h:
            row = r.px[y]
            x = 0
            while x < r.w:
                c, x0 = row[x], x
                while x < r.w and row[x] == c:
                    x += 1
                if c is not None:
                    runs.add((c, x0, x - x0))
        for key in sorted(k for k in open_ if k not in runs):
            rects.setdefault(key[0], []).append((key[1], open_.pop(key), key[2], y))
        for key in sorted(runs):
            open_.setdefault(key, y)
    colours = sorted(rects, key=lambda c: (-sum((e - s) * w for _, s, w, e in rects[c]), c))
    paths = []
    for c in colours:
        px = py = 0
        chunks = []
        for i, (x, s, w, e) in enumerate(sorted(rects[c], key=lambda q: (q[1], q[0]))):
            head = f"M{x} {s}" if i == 0 else f"m{x - px} {s - py}"
            chunks.append(f"{head}h{w}v{e - s}h-{w}z")
            px, py = x, s
        paths.append(f'    <path fill="{c}" d="{"".join(chunks)}"/>')
    return paths


# --------------------------------------------------------------------------- render


def render(renderer: CityRenderer, dataset: ContributionDataSet) -> str:
    """Render ``dataset`` as a pixel-art scene (called by ``CityRenderer.render``)."""
    cfg = renderer.config
    renderer._max_count = dataset.max_count
    p = build_palette(renderer.theme)
    transparent = renderer.background_mode in ("transparent", "transparent-sky")
    scenery = cfg.show_scenery
    r = Raster(LW, LH)

    cells = [(col, row, day) for col, row, day in renderer._build_grid(dataset) if day is not None]

    # --- lattice: the whole block must fit the canvas, so a very wide block (several years)
    # gets smaller cells instead of being cropped
    kk = 1.0
    if cells:
        xs_raw = [col * U[0] + row * V[0] for col, row, _ in cells]
        kk = min(1.0, 370.0 / (max(xs_raw) - min(xs_raw) + 10.0))
    u, v = (U[0] * kk, U[1] * kk), (V[0] * kk, V[1] * kk)
    corners = _corners(u, v)
    raw = [
        (col * u[0] + row * v[0], col * u[1] + row * v[1], col, row, day) for col, row, day in cells
    ]
    if raw:
        shift_x = 192 - (min(q[0] for q in raw) + max(q[0] for q in raw)) / 2
        shift_y = 208 - max(q[1] for q in raw)
    else:
        shift_x = shift_y = 0.0
    placed = [(x + shift_x, y + shift_y, col, row, day) for x, y, col, row, day in raw]

    # --- heights: the configured preset and mode, scaled so the tallest building stays on the canvas
    heights = [
        renderer._calculate_building_height(day.count, dataset.max_count) if day.count > 0 else 0.0
        for *_, day in placed
    ]
    f = 12 / 18
    for (_cx, cy, *_), h in zip(placed, heights, strict=True):
        if h > 0:
            f = min(f, (cy - 10) / (h * LANDMARK_BOOST))
    f *= kk
    landmark = None
    if any(h > 0 for h in heights):
        landmark = min(
            (i for i, h in enumerate(heights) if h > 0),
            key=lambda i: (-placed[i][4].count, placed[i][4].date),
        )

    # --- far edge of the block (the shoreline runs parallel to it)
    if placed:
        top_row = min(q[3] for q in placed)
        fx, fy = min((q for q in placed if q[3] == top_row), key=lambda q: q[2])[:2]
    else:
        fx, fy = 20.0, 193.0

    def far_y(x: float) -> float:
        return fy + SLOPE * (x - fx)

    # --- scene, back to front
    _draw_sky(r, p, transparent)
    if scenery:
        _draw_sun(r, p)
        _draw_ridges(r, p, _monthly(dataset))
        _draw_water(r, p)
        _draw_bridge(r, p)
    for x in range(LW):
        sy = max(HORIZON + 4, round(far_y(x) - 16 + _shore_wobble(x))) if scenery else HORIZON
        for y in range(sy, LH):
            r.put(x, y, _dither(x, y, min(1.0, (y - sy) / 40), p["land"], p["land_dk"]))
        if scenery:
            r.put(x, sy, p["outline"])

    tips: list[str] = []
    order = sorted(range(len(placed)), key=lambda i: (placed[i][1], placed[i][0]))
    half_w = max(abs(corners[0][0]), abs(corners[2][0]))
    for i in order:
        cx, cy, _col, _row, day = placed[i]
        if day.count == 0:
            if cfg.show_zero_tiles:
                r.fill_poly([(cx + q[0], cy + q[1]) for q in corners], p["lot"])
            continue
        hp = max(
            3 if kk >= 1.0 else 2,
            round(heights[i] * f * (LANDMARK_BOOST if i == landmark else 1.0)),
        )
        level = max(1, min(4, day.level))
        _draw_block(
            r,
            p,
            cx,
            cy,
            corners,
            hp,
            level,
            day.count,
            Lcg(day.date),
            i == landmark,
            cfg.show_windows,
        )
        if cfg.show_tooltips:
            plural = "" if day.count == 1 else "s"
            top = cy + corners[1][1] - hp - 1
            tips.append(
                f'    <rect x="{_num(cx - half_w)}" y="{_num(top)}" width="{_num(2 * half_w)}" '
                f'height="{_num(cy + corners[3][1] - top + 1)}" fill="#000" fill-opacity="0" '
                f'data-count="{day.count}"><title>{escape(day.date)}: {day.count} '
                f"contribution{plural}</title></rect>"
            )

    if scenery:
        left = min((q[0] for q in placed), default=0.0)
        right = max((q[0] for q in placed), default=0.0)
        bottom = max((q[1] for q in placed), default=208.0)
        _scatter_right(r, p, int(right - 25), HORIZON + 8, 222, Lcg("right-bushes"))
        _scatter_front(r, p, [(q[0], q[1]) for q in placed], left + 50, Lcg("front-bushes"))
        fg = Lcg("foreground")
        for bx, by, bw, bh in (
            (left - 8, bottom - 4, 26, 14),
            (left + 18, bottom + 18, 30, 15),
            (left + 62, bottom + 24, 28, 13),
        ):
            _bush_mass(r, p, bx, by, bw, bh, fg)
        r.fill_poly([(236, 227), (400, 160), (400, 182), (300, 227)], p["road"])
        r.line(236, 227, 400, 160, p["outline"])
        r.line(300, 227, 400, 182, p["outline"])
        for i in range(12):
            x0, y0 = 262 + i * 11, 215 - i * 4.7
            r.line(x0, y0, x0 + 4, y0 - 2, p["road_ln"])
        for bx, by, bw, bh in ((366, 218, 40, 18), (396, 204, 30, 15)):
            _bush_mass(r, p, bx, by, bw, bh, fg)

    # --- SVG
    user = f"@{dataset.username}" if dataset.username else "a developer"
    title = cfg.custom_title or f"Contribution City of {user}"
    if dataset.days:
        desc = (
            f"Pixel-art city scene of {dataset.total_contributions:,} contributions by {user} "
            f"between {dataset.start_date} and {dataset.end_date}. "
            f"Busiest day: {dataset.max_count} contributions. "
            f"Longest streak: {dataset.max_streak} days."
        )
    else:
        desc = "Contribution city with no contribution data."
    prefix = cfg.id_prefix
    tid, did = (f"{prefix}-title", f"{prefix}-desc") if prefix else ("cc-title", "cc-desc")
    scope_attr = f' class="{prefix}"' if prefix else ""
    w, h = cfg.width, cfg.height
    scale = max(
        w / LW, h / LH
    )  # "cover": a different aspect ratio crops the scene, never stretches it
    tx, ty = (w - LW * scale) / 2, (h - LH * scale) / 2
    tx = 0.0 if abs(tx) < scale else tx
    ty = 0.0 if abs(ty) < scale else ty
    move = f"translate({_num(tx)} {_num(ty)}) " if tx or ty else ""
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'shape-rendering="crispEdges"{scope_attr} role="img" aria-labelledby="{tid} {did}">',
        f'  <title id="{tid}">{escape(title)}</title>',
        f'  <desc id="{did}">{escape(desc)}</desc>',
        f'  <g transform="{move}scale({_num(scale)})">',
        *_emit_paths(r),
    ]
    if not dataset.days:
        parts.append(
            f'    <text x="{LW // 2}" y="{LH // 2}" text-anchor="middle" font-family="monospace" '
            f'font-size="8" fill="{p["t"].text_secondary}">No contribution data to display</text>'
        )
    parts += tips
    parts += ["  </g>", "</svg>"]
    return "\n".join(parts)
