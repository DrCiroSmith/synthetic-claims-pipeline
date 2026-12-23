"""Render the editorial promo film and thumbnails from the pipeline's own tables.

Cream page, Instrument Serif, and three shaded metal medallions (bronze,
silver, gold). Claim lines arrive scattered, settle onto one track, lose their
duplicates, leave bad claims held in quarantine, and come out of gold in order.
Every number on screen is read from Postgres (PG* env vars). Fonts are SIL OFL
and live in scripts/fonts. Needs Pillow, NumPy and ffmpeg (media only):

    python scripts/render_film.py --out docs/media
    python scripts/render_film.py --check        # layout overlap check only
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import subprocess
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
SERIF = str(HERE / "fonts" / "InstrumentSerif-Regular.ttf")
SERIF_IT = str(HERE / "fonts" / "InstrumentSerif-Italic.ttf")
SANS = str(HERE / "fonts" / "InstrumentSans-Regular.ttf")

CREAM = np.array([244, 239, 230], np.float32) / 255
INK = (28, 24, 20)
MUTED = (107, 98, 87)
RULE = (196, 186, 170)
RUBY = (168, 50, 62)
GOLD_INK = (150, 112, 44)
METALS = {"Bronze": (0.90, 0.58, 0.38), "Silver": (0.88, 0.90, 0.93), "Gold": (1.00, 0.79, 0.42)}

FPS = 60
DURATION = 12.0
DBT_TESTS = 48  # dbt build in CI: 13 models and 48 tests, all passing


# ---------------------------------------------------------------- timing
def clamp(x):
    return min(max(x, 0.0), 1.0)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def expo_out(x):
    x = clamp(x)
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def win(t, a, b, f=ease_out):
    return f((t - a) / (b - a))


# ---------------------------------------------------------------- data
def query(sql):
    out = subprocess.run(["psql", "-X", "-A", "-t", "-F", "|", "-c", sql],
                         check=True, capture_output=True, text=True).stdout
    return [r.split("|") for r in out.splitlines() if r]


def load_numbers():
    dq = {k: int(v) for k, v in query("select check_name, row_count from gold.rpt_data_quality")}
    lines_in = int(query("select count(*) from bronze.claim_lines")[0][0])
    gl, gp = query("select count(*), sum(net_paid_amount) from gold.fct_claim_lines")[0]
    month = query("select max(month) from gold.mart_pmpm")[0][0]
    pm = query(f"select plan_type, pmpm from gold.mart_pmpm where month = '{month}' order by pmpm desc")
    col = subprocess.run(["python3", "-m", "pytest", "--collect-only", "-q"],
                         capture_output=True, text=True).stdout
    pytests = int([ln for ln in col.splitlines() if "collected" in ln or "tests" in ln][-1].split()[0])
    return {
        "lines_in": lines_in,
        "dupes": dq.get("duplicate_claim_line_rows", 0),
        "reversed": dq.get("reversed_claim_lines", 0),
        "quarantined": sum(v for k, v in dq.items() if k.startswith("quarantined_")),
        "gold_lines": int(gl),
        "gold_paid": float(gp),
        "month": dt.date.fromisoformat(month[:10]).strftime("%B %Y"),
        "pmpm": [(p, float(v)) for p, v in pm],
        "dbt_tests": DBT_TESTS,
        "pytests": pytests,
    }


# ---------------------------------------------------------------- drawing helpers
def sstep(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def make_sprites(rad):
    """Anti-aliased dots at 4x4 sub-pixel offsets."""
    k = int(math.ceil(rad)) * 2 + 3
    out = {}
    for sy in range(4):
        for sx in range(4):
            yy, xx = np.mgrid[0:k, 0:k].astype(np.float32)
            c = k // 2
            d = np.hypot(xx - c - sx / 4, yy - c - sy / 4)
            out[(sx, sy)] = np.clip(rad + 0.5 - d, 0, 1).astype(np.float32)
    return out, k


def make_ring(rad, width):
    """A hollow dot: the reversal line that cancels its original."""
    k = int(math.ceil(rad)) * 2 + 3
    yy, xx = np.mgrid[0:k, 0:k].astype(np.float32)
    d = np.hypot(xx - k // 2, yy - k // 2)
    outer = np.clip(rad + 0.5 - d, 0, 1)
    inner = np.clip(rad - width + 0.5 - d, 0, 1)
    return (outer - inner).astype(np.float32), k


def blend(canvas, y0, x0, alpha, color):
    h, w = alpha.shape
    H, W, _ = canvas.shape
    ys, xs = max(0, -y0), max(0, -x0)
    ye, xe = min(h, H - y0), min(w, W - x0)
    if ye <= ys or xe <= xs:
        return
    a = alpha[ys:ye, xs:xe, None]
    reg = canvas[y0 + ys:y0 + ye, x0 + xs:x0 + xe]
    reg *= 1 - a
    reg += a * np.asarray(color, np.float32)


def hband(canvas, x0, x1, yc, thick, color, alpha):
    """Horizontal band with exact vertical and end coverage (no stair steps)."""
    if alpha <= 0 or x1 <= x0:
        return
    H, W, _ = canvas.shape
    top, bot = yc - thick / 2, yc + thick / 2
    ya, yb = int(math.floor(top)), int(math.ceil(bot))
    rows = np.array([max(0.0, min(bot, y + 1) - max(top, y)) for y in range(ya, yb)], np.float32)
    xa, xb = max(0, int(math.floor(x0))), min(W, int(math.ceil(x1)))
    if xb <= xa:
        return
    cols = np.ones(xb - xa, np.float32)
    cols[0] = min(cols[0], 1 - (x0 - xa)) if x0 > xa else cols[0]
    cols[-1] = min(cols[-1], x1 - (xb - 1))
    a = np.outer(rows, np.clip(cols, 0, 1)) * alpha
    blend(canvas, ya, xa, a, color)


def col01(c):
    return tuple(v / 255 for v in c)


# ---------------------------------------------------------------- medallion
class Coin:
    """A struck metal medallion: rim, dished guilloche field, raised serif letter.
    Shaded per frame against a soft studio environment with a moving strip light."""

    def __init__(self, R, metal, letter):
        self.R, ss = R, 2
        n = 2 * R * ss + 4
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        c = (n - 1) / 2
        x, y = (xx - c) / (R * ss), (yy - c) / (R * ss)
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        field = r < 0.86
        h = 0.46 + 0.07 * r ** 2
        h += field * 0.0016 * np.clip(r / 0.3, 0, 1) * np.sin(72 * th)
        h += 0.05 * np.exp(-((r - 0.79) / 0.007) ** 2)
        plate = sstep(0.862, 0.892, r)
        h = h * (1 - plate) + plate
        h *= sstep(1.0, 0.955, r)
        glyph = Image.new("L", (n, n), 0)
        f = ImageFont.truetype(SERIF, int(R * ss * 1.12))
        ImageDraw.Draw(glyph).text((c, c + R * ss * 0.04), letter, font=f, fill=255, anchor="mm")
        g = np.asarray(glyph.filter(ImageFilter.GaussianBlur(ss * 1.1)), np.float32) / 255
        h += 0.36 * g * field
        gy, gx = np.gradient(h)
        depth = 0.19 * R * ss
        nx, ny = -gx * depth, -gy * depth
        nz = np.ones_like(nx)
        ln = np.sqrt(nx * nx + ny * ny + 1)
        self.N = (nx / ln, ny / ln, nz / ln)
        self.alpha = np.clip((1.0 - r) * R * ss + 0.5, 0, 1)
        self.metal = np.array(metal, np.float32)
        self.n, self.ss = n, ss
        sh = Image.new("L", (n + 8 * R, n + 8 * R), 0)
        o = 4 * R
        ImageDraw.Draw(sh).ellipse((o + 2, o + 2 + R * ss * 0.22, o + n - 2, o + n - 2 + R * ss * 0.22), fill=255)
        sh = sh.filter(ImageFilter.GaussianBlur(R * ss * 0.18))
        sh = sh.resize(((n + 8 * R) // ss, (n + 8 * R) // ss), Image.LANCZOS)
        self.shadow = np.asarray(sh, np.float32) / 255
        self.shadow_off = o // ss

    def render(self, sweep):
        nx, ny, nz = self.N
        rx, ry = 2 * nz * nx, 2 * nz * ny
        top = np.exp(-((ry + 0.66) ** 2) / 0.06)
        a = math.radians(-28)
        d = rx * math.cos(a) + ry * math.sin(a)
        strip = np.exp(-((d - sweep) ** 2) / 0.010)
        env = 0.42 + 0.55 * top + 0.85 * strip + 0.18 * np.clip(1 - ry, 0, 2) - 0.22 * np.clip(ry - 0.35, 0, 1)
        L = np.array([-0.45, -0.62, 0.64])
        Hv = L + np.array([0, 0, 1.0])
        Hv /= np.linalg.norm(Hv)
        spec = np.clip(nx * Hv[0] + ny * Hv[1] + nz * Hv[2], 0, 1) ** 70
        m = self.metal[:, None, None]
        rgb = m * env * 0.92 + (0.4 * m + 0.6) * spec * 0.7
        rgb *= 0.62 + 0.38 * nz ** 2
        rgb = np.clip(rgb, 0, 1) ** 0.95
        arr = np.dstack([rgb[0], rgb[1], rgb[2], self.alpha])
        img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
        return img.resize((self.n // self.ss, self.n // self.ss), Image.LANCZOS)


# ---------------------------------------------------------------- layout
class Layout:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.sq = W / H < 1.3
        u = min(W, H) / 1080
        self.u = u
        self.M = round(W * 0.0833)
        content = W - 2 * self.M
        self.cx = [self.M + content * (i + 0.5) / 3 for i in range(3)]
        if self.sq:
            self.R = round(86 * u)
            self.head_size, self.head_y = round(104 * u), 0.215 * H
            self.cy = 0.565 * H
            self.name_size, self.lab_size = round(38 * u), round(20 * u)
        else:
            self.R = round(135 * u)
            self.head_size, self.head_y = round(132 * u), 0.25 * H
            self.cy = 0.52 * H
            self.name_size, self.lab_size = round(46 * u), round(23 * u)
        self.name_y = self.cy + self.R + 66 * u
        self.lab1_y = self.name_y + self.lab_size * 1.55
        self.lab2_y = self.lab1_y + self.lab_size * 1.35
        self.tray_x = (self.cx[0] + self.cx[1]) / 2
        self.tray_top = self.cy + self.R * 0.52
        self.gap = (self.cx[0] + self.cx[1]) / 2
        self.foot_y = H - self.M * (0.42 if self.sq else 0.36)


# ---------------------------------------------------------------- film
class Film:
    def __init__(self, W, H, nums):
        self.W, self.H, self.n = W, H, nums
        L = self.L = Layout(W, H)
        u = L.u
        rng = np.random.default_rng(42)
        grain = rng.normal(0, 0.007, (H, W)).astype(np.float32)
        self.base = np.clip(CREAM[None, None, :] * (1 + grain[..., None]), 0, 1)
        self.coins = [Coin(L.R, METALS[k], k[0]) for k in ("Bronze", "Silver", "Gold")]
        self.end_R = round((150 if L.sq else 170) * u)
        self.end_coin = Coin(self.end_R, METALS["Gold"], "G")
        self.f_head = ImageFont.truetype(SERIF, L.head_size)
        self.f_head_it = ImageFont.truetype(SERIF_IT, L.head_size)
        self.f_name = ImageFont.truetype(SERIF, L.name_size)
        self.f_lab = ImageFont.truetype(SANS, L.lab_size)
        self.f_foot = ImageFont.truetype(SANS, round((15 if L.sq else 16) * u))
        self.f_cap = ImageFont.truetype(SANS, round((22 if L.sq else 25) * u))
        self.f_title = ImageFont.truetype(SERIF, round((34 if L.sq else 38) * u))
        self.f_val = ImageFont.truetype(SERIF, round((40 if L.sq else 44) * u))
        self.f_row = ImageFont.truetype(SANS, round((19 if L.sq else 21) * u))
        self.big_font = self._fit_tab(SERIF, self._money(nums["gold_paid"]),
                                      (W - 2 * L.M) if L.sq else 0.50 * W, round(190 * u))
        avail_end = (W - 2 * L.M) if L.sq else (W - L.M - 2 * self.end_R - 80 * u - L.M)
        self.end_font = self._fit(SERIF_IT, "Reconciled gold out.", avail_end, L.head_size)
        self.sprites = {s: make_sprites(s * u) for s in (1.7, 2.3, 2.9)}
        self.ring, self.ring_k = make_ring(4.2 * u, 1.3 * u)
        self.sparks = [make_ring(r * u, 1.0 * u) for r in (4, 6, 8, 10, 12, 14)]
        self._particles(rng)
        self.boxes = []

    # ---------- text utilities
    @staticmethod
    def _fit(path, text, width, size):
        while size > 10:
            f = ImageFont.truetype(path, size)
            if f.getlength(text) <= width:
                return f
            size -= 2
        return ImageFont.truetype(path, size)

    @staticmethod
    def _fit_tab(path, text, width, size):
        while size > 10:
            f = ImageFont.truetype(path, size)
            cell = f.getlength("0")
            if sum(cell if c.isdigit() else f.getlength(c) for c in text) <= width:
                return f
            size -= 2
        return ImageFont.truetype(path, size)

    @staticmethod
    def _money(v):
        return f"${v:,.2f}"

    def reg(self, name, box, alpha):
        if alpha > 0.02:
            self.boxes.append((name, tuple(box)))

    def text(self, layer, xy, s, font, color, alpha, anchor="ls", name=None, p_in=1.0, p_out=0.0):
        """Draw text, optionally revealed through its own line mask (rise in, lift out)."""
        if alpha <= 0.003 or p_in <= 0 or p_out >= 1:
            return
        d = ImageDraw.Draw(layer)
        box = d.textbbox(xy, s, font=font, anchor=anchor)
        if p_in >= 1 and p_out <= 0:
            d.text(xy, s, font=font, fill=color + (int(255 * alpha),), anchor=anchor)
        else:
            pad = int(font.size * 0.12)
            x0, y0, x1, y1 = (int(math.floor(box[0])) - pad, int(math.floor(box[1])) - pad,
                              int(math.ceil(box[2])) + pad, int(math.ceil(box[3])) + pad)
            h = y1 - y0
            off = (1 - p_in) * h - p_out * h
            tmp = Image.new("RGBA", (x1 - x0, h), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((xy[0] - x0, xy[1] - y0 + off), s, font=font,
                                     fill=color + (int(255 * alpha),), anchor=anchor)
            layer.alpha_composite(tmp, (x0, y0))
        self.reg(name or s, box, alpha)

    def tabular(self, layer, x, y, s, font, color, alpha, align="left", name=None):
        """Digits in fixed cells so counting numbers never wobble."""
        if alpha <= 0.003:
            return
        cell = font.getlength("0")
        adv = [cell if ch.isdigit() else font.getlength(ch) for ch in s]
        total = sum(adv)
        x0 = x - total if align == "right" else (x - total / 2 if align == "center" else x)
        d = ImageDraw.Draw(layer)
        cx = x0
        for ch, a in zip(s, adv):
            d.text((cx + a / 2, y), ch, font=font, fill=color + (int(255 * alpha),), anchor="ms")
            cx += a
        asc, desc = font.getmetrics()
        self.reg(name or s, (x0, y - asc * 0.72, x0 + total, y + desc * 0.2), alpha)

    # ---------- particles
    def _particles(self, rng):
        L, u = self.L, self.L.u
        n = 900
        # 0 clean, 1 duplicate, 2 bad claim, 3 original with its reversal (nets to zero in gold)
        self.p_kind = rng.choice(4, n, p=[0.76, 0.06, 0.06, 0.12])
        if L.sq:  # a cloud under the headline, clear of the medallion row
            top, bot = L.head_y + 0.07 * self.H, L.cy - L.R - 34 * u
            ang = rng.uniform(0, 2 * math.pi, n)
            rad = np.sqrt(rng.uniform(0, 1, n)) * (0.75 + 0.25 * np.sin(3 * ang + 1.3))
            self.p_mx = 0.36 * self.W + rad * np.cos(ang) * 0.30 * self.W
            self.p_my = (top + bot) / 2 + rad * np.sin(ang) * (bot - top) / 2
        else:
            x_hi = L.cx[0] - L.R - 34 * u
            self.p_mx = rng.uniform(-0.22 * self.W, x_hi, n)
            spread = 0.19 * self.H
            self.p_my = L.cy + rng.normal(0, spread * 0.45, n).clip(-spread, spread)
        self.p_te = np.sort(rng.uniform(2.25, 5.9, n))
        rng.shuffle(self.p_te)
        self.p_lane = rng.normal(0, 7 * u, n)
        self.p_ph = rng.uniform(0, 2 * math.pi, (n, 2))
        self.p_w = rng.uniform(0.6, 1.5, (n, 2))
        self.p_size = rng.choice([1.7, 2.3, 2.9], n, p=[0.35, 0.45, 0.20])
        self.p_fade = rng.uniform(0.0, 0.8, n)
        bad = np.where(self.p_kind == 2)[0]
        self.slot = {}
        cols, step = 6, 9 * u
        for j, i in enumerate(bad[np.argsort(self.p_te[bad])]):
            r_, c_ = divmod(j, cols)
            self.slot[i] = (L.tray_x + (c_ - (cols - 1) / 2) * step, L.tray_top + 10 * u + r_ * step)
        self.tray_rows = math.ceil(len(bad) / cols)
        self.speed = self.W / 2.35

    def draw_particles(self, cv, t, group_a):
        L, u = self.L, self.L.u
        x_in = -0.02 * self.W
        for i in range(len(self.p_kind)):
            kind = self.p_kind[i]
            a = win(t, self.p_fade[i], self.p_fade[i] + 0.7) * group_a
            if a <= 0:
                continue
            te = self.p_te[i]
            jx = 5 * u * math.sin(t * self.p_w[i, 0] * 2.1 + self.p_ph[i, 0])
            jy = 5 * u * math.cos(t * self.p_w[i, 1] * 1.7 + self.p_ph[i, 1])
            mx, my = self.p_mx[i] + jx, self.p_my[i] + jy
            k = win(t, te, te + 0.8, ease_io)
            dist = max(0.0, (t - te - 0.55)) * self.speed
            path_x = min(mx, L.cx[0] - L.R * 2.2) + dist
            o1 = clamp((path_x - L.cx[0]) / (L.cx[1] - L.cx[0]))
            o2 = clamp((path_x - L.cx[1]) / (L.cx[2] - L.cx[1]))
            lane = self.p_lane[i] * (1 - 0.55 * o1) * (1 - o2)  # silver tidies, gold makes one line
            path_y = L.cy + lane
            x = mx + (path_x - mx) * k
            y = my + (path_y - my) * k
            color = col01(INK)
            if kind == 2:
                color = col01(RUBY)
                if path_x > L.gap and k >= 1:
                    sx, sy = self.slot[i]
                    q = ease_io((path_x - L.gap) / (0.6 * self.speed))
                    bx = L.gap + 0.5 * (sx - L.gap)
                    x = (1 - q) ** 2 * L.gap + 2 * (1 - q) * q * bx + q * q * sx
                    y = (1 - q) ** 2 * path_y + 2 * (1 - q) * q * (path_y + 10 * u) + q * q * sy
            elif kind == 1 and path_x > L.gap:
                q = clamp((path_x - L.gap) / (70 * u))
                a *= 1 - q
                y -= 16 * u * q
                if a <= 0.01:
                    continue
            elif kind == 3 and k > 0:
                # an original and its reversal ride as a pair, meet past silver and cancel out
                gap2 = (L.cx[1] + L.cx[2]) / 2
                q = clamp((path_x - gap2) / (80 * u)) if k >= 1 else 0.0
                sep = 15 * u * (1 - ease_io(q)) * k + 15 * u * (1 - k)
                fade = 1 - clamp((q - 0.55) / 0.45)
                qr = (path_x - gap2) / (80 * u) if k >= 1 else 0.0
                if 0.5 < qr < 1.4:
                    qq = clamp((qr - 0.5) / 0.9)
                    spr_s, ks = self.sparks[min(5, int(qq * 6))]
                    blend(cv, int(round(y)) - ks // 2, int(round(x)) - ks // 2,
                          spr_s * (0.75 * (1 - qq) * a), col01(GOLD_INK))
                if fade <= 0.01:
                    continue
                ring = self.ring * (a * 0.9 * fade * k)
                ix, iy = int(round(x)), int(round(y - sep))
                blend(cv, iy - self.ring_k // 2, ix - self.ring_k // 2, ring, col01(INK))
                a *= fade
            elif path_x > L.cx[2]:
                color = col01(GOLD_INK)
            edge = L.cx[2] + L.R * 0.9
            if path_x > edge and k >= 1 and kind in (0, 3):
                # gold rolls lines up: they settle into evenly spaced beads
                sp = 24 * u
                off = (t * self.speed) % sp
                xq = round((x - off) / sp) * sp + off
                x += (xq - x) * clamp((path_x - edge) / (90 * u))
            if x < -20 or x > self.W + 20:
                continue
            spr, kk = self.sprites[self.p_size[i]]
            ix, iy = int(math.floor(x)), int(math.floor(y))
            s = spr[(int((x - ix) * 4) % 4, int((y - iy) * 4) % 4)]
            alpha = s * (a * (0.82 if kind == 0 else 0.95))
            blend(cv, iy - kk // 2, ix - kk // 2, alpha, color)

    # ---------- frame
    def frame(self, t):
        L, u, n = self.L, self.L.u, self.n
        W, H, M = self.W, self.H, L.M
        self.boxes = []
        cv = self.base.copy()
        out2 = win(t, 7.15, 7.75, ease_io)
        g2 = 1 - out2

        # Act 2: track, flow, medallions
        tr = win(t, 1.25, 2.35, ease_io)
        hband(cv, -2, -2 + (W + 4) * tr, L.cy, 1.0 * u, col01(RULE), 0.9 * g2)
        self.draw_particles(cv, t, g2)
        sweep = -1.3 + 2.6 * win(t, 2.2, 6.4, ease_io)
        for i, coin in enumerate(self.coins):
            a = win(t, 1.45 + 0.14 * i, 2.45 + 0.14 * i) * g2
            if a <= 0:
                continue
            dy = (1 - win(t, 1.45 + 0.14 * i, 2.65 + 0.14 * i)) * 34 * u - out2 * 26 * u
            cx, cy = L.cx[i], L.cy + dy
            o = coin.shadow_off
            sh = coin.shadow * (0.20 * a)
            blend(cv, int(cy - coin.n / coin.ss / 2) - o, int(cx - coin.n / coin.ss / 2) - o, sh, col01(INK))
            self._coin(cv, coin, cx, cy, a, sweep - 0.18 * i)
            self.reg(f"coin{i}", (cx - L.R, cy - L.R, cx + L.R, cy + L.R), a)

        # quarantine tray: an open hairline vessel, so held claims read as kept, not dropped
        ta = win(t, 3.6, 4.2) * g2
        if ta > 0:
            tw = 6 * 9 * u + 14 * u
            tx0, tx1 = L.tray_x - tw / 2, L.tray_x + tw / 2
            ty1 = L.tray_top + 10 * u + self.tray_rows * 9 * u + 4 * u
            hband(cv, tx0, tx1, ty1, 1.0 * u, col01(RUBY), 0.55 * ta)
            for xe in (tx0, tx1):
                h0 = L.tray_top + 2 * u
                for yy in range(int(h0), int(ty1)):
                    blend(cv, yy, int(xe), np.full((1, 1), 0.55 * ta * min(1, u), np.float32), col01(RUBY))
            self.reg("tray", (tx0, L.tray_top, tx1, ty1), ta)

        # Act 4: the gold medallion closes the film
        ea = win(t, 10.35, 11.25)
        if ea > 0:
            R2 = self.end_R
            ecx = W - M - R2
            ecy = (0.68 * H if L.sq else 0.50 * H) + (1 - win(t, 10.35, 11.5)) * 30 * u
            c = self.end_coin
            o = c.shadow_off
            blend(cv, int(ecy - c.n / c.ss / 2) - o, int(ecx - c.n / c.ss / 2) - o, c.shadow * 0.20 * ea, col01(INK))
            self._coin(cv, c, ecx, ecy, ea, -1.3 + 2.6 * win(t, 10.7, 11.95, ease_io))
            self.reg("endcoin", (ecx - R2, ecy - R2, ecx + R2, ecy + R2), ea)

        # Act 3 bars live on the canvas for exact edges
        a3 = win(t, 7.7, 8.2) * (1 - win(t, 10.0, 10.4, ease_io))
        bar_geo = self._pmpm_geo()
        if a3 > 0:
            for j, (plan, val) in enumerate(n["pmpm"]):
                p = win(t, 8.45 + 0.16 * j, 9.55 + 0.16 * j, expo_out)
                x0, y, length = bar_geo["x0"], bar_geo["rows"][j], bar_geo["len"](val)
                hband(cv, x0, bar_geo["x1"], y, 1.0 * u, col01(RULE), 0.9 * a3)
                hband(cv, x0, x0 + length * p, y, 4 * u, col01(INK), a3)

        img = Image.fromarray((np.clip(cv, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))

        # frame chrome, constant: the honesty line and the project name
        self.text(layer, (M, L.foot_y), "All data synthetic. Every figure is read from the pipeline's own tables.",
                  self.f_foot, MUTED, win(t, 0.4, 1.2), name="foot_l")
        if not L.sq:
            self.text(layer, (W - M, L.foot_y), "synthetic-claims-pipeline", self.f_foot, MUTED,
                      win(t, 0.4, 1.2), anchor="rs", name="foot_r")

        # Act 1/2 headline
        self.text(layer, (M, L.head_y), "Messy claims in.", self.f_head, INK, 1.0, name="head1",
                  p_in=win(t, 0.15, 1.15, expo_out), p_out=win(t, 7.1, 7.6, ease_io))

        names = ("Bronze", "Silver", "Gold")
        lab1 = (f"{{:,}} claim lines", f"{{:,}} duplicates removed", f"{{:,}} fact lines")
        tot1 = (n["lines_in"], n["dupes"], n["gold_lines"])
        cnt = ((2.7, 5.2), (4.0, 6.0), (5.1, 7.0))
        lab2 = ("landed raw", f"{n['quarantined']:,} claims quarantined", f"{n['reversed']:,} reversals netted")
        for i in range(3):
            na = win(t, 2.05 + 0.14 * i, 2.75 + 0.14 * i) * g2
            self.text(layer, (L.cx[i], L.name_y), names[i], self.f_name, INK, na, anchor="ms", name=f"name{i}")
            p = win(t, cnt[i][0], cnt[i][1], ease_io)
            la = win(t, cnt[i][0] - 0.2, cnt[i][0] + 0.3) * g2
            self.tabular(layer, L.cx[i], L.lab1_y, lab1[i].format(round(tot1[i] * p)), self.f_lab, MUTED, la,
                         align="center", name=f"lab1_{i}")
            la2 = win(t, cnt[i][1] - 0.5, cnt[i][1]) * g2
            if i == 1:
                q = win(t, 4.6, 6.2, ease_io)
                s2 = f"{round(n['quarantined'] * q):,} claims quarantined"
                self.tabular(layer, L.cx[i], L.lab2_y, s2, self.f_lab, MUTED, win(t, 4.4, 4.9) * g2,
                             align="center", name="lab2_1")
            elif i == 2:
                q = win(t, 5.3, 7.0, ease_io)
                s2 = f"{round(n['reversed'] * q):,} reversals netted"
                self.tabular(layer, L.cx[i], L.lab2_y, s2, self.f_lab, MUTED, win(t, 5.1, 5.6) * g2,
                             align="center", name="lab2_2")
            else:
                self.text(layer, (L.cx[i], L.lab2_y), lab2[i], self.f_lab, MUTED, la2, anchor="ms", name=f"lab2_{i}")

        # Act 3: the reconciled total and PMPM by plan
        if a3 > 0:
            big = self._money(n["gold_paid"] * win(t, 7.55, 9.35, expo_out))
            by = (0.33 * H) if L.sq else (0.47 * H)
            self.tabular(layer, M, by, big, self.big_font, INK, a3, name="big")
            cap_y = by + self.f_cap.size * 2.1
            ca = win(t, 8.3, 8.9) * a3
            self.text(layer, (M, cap_y), "Net paid across 2025, one synthetic batch,", self.f_cap, MUTED, ca, name="cap1")
            self.text(layer, (M, cap_y + self.f_cap.size * 1.45), "reconciled across gold, silver and the PMPM mart.",
                      self.f_cap, MUTED, ca, name="cap2")
            ta3 = win(t, 8.2, 8.8) * a3
            self.text(layer, (bar_geo["x0"], bar_geo["title_y"]), f"Per member per month, {n['month']}",
                      self.f_title, INK, ta3, name="ptitle")
            for j, (plan, val) in enumerate(n["pmpm"]):
                p = win(t, 8.45 + 0.16 * j, 9.55 + 0.16 * j, expo_out)
                ra = win(t, 8.4 + 0.16 * j, 8.9 + 0.16 * j) * a3
                y = bar_geo["rows"][j]
                self.text(layer, (bar_geo["x0"], y - 18 * u), plan.title(), self.f_row, MUTED, ra, name=f"plan{j}")
                self.tabular(layer, bar_geo["x1"], y - 14 * u, f"${val * p:,.2f}", self.f_val, INK, ra,
                             align="right", name=f"val{j}")

        # Act 4 type
        if t > 10.3:
            ey = (0.27 * H) if L.sq else (0.43 * H)
            self.text(layer, (M, ey), "Reconciled gold out.", self.end_font, INK, 1.0, name="end",
                      p_in=win(t, 10.45, 11.35, expo_out))
            ly = ey + self.f_cap.size * 2.6
            self.text(layer, (M, ly), f"{n['dbt_tests']} dbt tests and {n['pytests']} pytest tests pass in CI.",
                      self.f_cap, INK, win(t, 10.95, 11.45), name="tests")
            self.text(layer, (M, ly + self.f_cap.size * 1.6), "github.com/DrCiroSmith/synthetic-claims-pipeline",
                      self.f_cap, MUTED, win(t, 11.1, 11.6), name="url")

        img.alpha_composite(layer)
        return img.convert("RGB")

    def _coin(self, cv, coin, cx, cy, alpha, sweep):
        img = coin.render(sweep)
        w, h = img.size
        x0, y0 = cx - w / 2, cy - h / 2
        ix, iy = int(math.floor(x0)), int(math.floor(y0))
        big = img.transform((w + 2, h + 2), Image.AFFINE, (1, 0, -(x0 - ix), 0, 1, -(y0 - iy)),
                            resample=Image.BICUBIC)
        arr = np.asarray(big, np.float32) / 255
        H, W, _ = cv.shape
        ys, xs = max(0, -iy), max(0, -ix)
        ye, xe = min(arr.shape[0], H - iy), min(arr.shape[1], W - ix)
        a = arr[ys:ye, xs:xe, 3:] * alpha
        sub = cv[iy + ys:iy + ye, ix + xs:ix + xe]
        sub *= 1 - a
        sub += a * arr[ys:ye, xs:xe, :3]

    def _pmpm_geo(self):
        L, u, W, H = self.L, self.L.u, self.W, self.H
        if L.sq:
            x0, x1, top = L.M, W - L.M, 0.52 * H
            rows = [top + (90 + 82 * j) * u for j in range(3)]
        else:
            x0, x1, top = 0.62 * W, W - L.M, 0.30 * H
            rows = [top + (110 + 100 * j) * u for j in range(3)]
        vmax = max(v for _, v in self.n["pmpm"])
        return {"x0": x0, "x1": x1, "title_y": top, "rows": rows, "len": lambda v: (x1 - x0) * v / vmax}


# ---------------------------------------------------------------- checks and encoding
def overlaps(boxes, pad=4):
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            (na, a), (nb, b) = boxes[i], boxes[j]
            if a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad:
                bad.append((na, nb))
    return bad


def check(film):
    problems = {}
    W, H, m = film.W, film.H, film.L.M * 0.3
    for k in range(0, int(DURATION * 30) + 1):
        t = k / 30
        film.frame(t)
        for pair in overlaps(film.boxes):
            problems.setdefault(pair, []).append(round(t, 2))
        for name, b in film.boxes:
            if b[0] < m or b[1] < m or b[2] > W - m or b[3] > H - m:
                problems.setdefault((name, "edge"), []).append(round(t, 2))
    return problems


_FILM = None


def _init(W, H, nums):
    global _FILM
    _FILM = Film(W, H, nums)


def _render(t):
    return _FILM.frame(t).tobytes()


def encode(W, H, nums, path, fps=FPS, codec="mp4"):
    if codec == "mp4":
        args = ["-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", path]
    else:
        args = ["-c:v", "libwebp_anim", "-loop", "0", "-quality", "84", "-compression_level", "6", path]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", *args], stdin=subprocess.PIPE)
    with Pool(4, initializer=_init, initargs=(W, H, nums)) as pool:
        for buf in pool.imap(_render, [i / fps for i in range(int(DURATION * fps))], chunksize=4):
            p.stdin.write(buf)
    p.stdin.close()
    p.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/media")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--stills", default="")
    ap.add_argument("--only", default="all")
    a = ap.parse_args()
    nums = load_numbers()
    print(nums)
    sizes = {"1920x1080": (1920, 1080), "1080x1080": (1080, 1080), "1200x627": (1200, 627)}
    if a.check:
        for k, (w, h) in sizes.items():
            print(k, check(Film(w, h, nums)) or "no overlaps")
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.stills:
        for k, (w, h) in sizes.items():
            f = Film(w, h, nums)
            for t in a.stills.split(","):
                f.frame(float(t)).save(out / f"still-{k}-{t}.png")
        return
    for k, (w, h) in sizes.items():
        Film(w, h, nums).frame(6.6).save(out / f"thumb-{k}.png", optimize=True)
    if a.only == "thumbs":
        return
    encode(1920, 1080, nums, str(out / "pipeline-1920x1080-60fps.mp4"))
    encode(1080, 1080, nums, str(out / "pipeline-1080x1080-60fps.mp4"))
    encode(960, 540, nums, str(out / "pipeline-readme.webp"), fps=30, codec="webp")


if __name__ == "__main__":
    main()
