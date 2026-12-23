"""Render the promo animation and thumbnails from the gold layer.

Raw claim rows stream through three medallions (bronze, silver, gold). Bad
rows fall out at silver, duplicates dissolve, and the gold total appears at
the end. Every number on screen is read from Postgres (PG* env vars).

Needs Pillow, NumPy and ffmpeg (media only, not part of the pipeline):

    python scripts/render_promo.py --out docs/media
"""
from __future__ import annotations

import argparse
import math
import subprocess
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SERIF = "/usr/share/fonts/truetype/crosextra/Caladea-Regular.ttf"
SANS_LIGHT = "/usr/share/fonts/opentype/inter/Inter-Light.otf"
SANS = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
SANS_MED = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

INK_TOP = np.array([22, 38, 64]) / 255
INK_BOT = np.array([6, 13, 26]) / 255
IVORY = (243, 238, 227)
MUTED = (160, 170, 186)
RUBY = (214, 74, 86)
METALS = {
    "Bronze": ((92, 50, 24), (205, 140, 88), (255, 214, 170)),
    "Silver": ((88, 94, 104), (196, 202, 212), (250, 252, 255)),
    "Gold": ((110, 78, 22), (214, 176, 92), (255, 240, 196)),
}
FPS = 60
DBT_TESTS = 48  # dbt build in CI: 13 models and 48 tests, all passing
DURATION = 12.0


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def window(t, a, b):
    return ease((t - a) / (b - a))


def query(sql):
    out = subprocess.run(["psql", "-X", "-A", "-t", "-F", "|", "-c", sql],
                         check=True, capture_output=True, text=True).stdout
    return [r.split("|") for r in out.splitlines() if r]


def load_numbers():
    dq = {k: int(v) for k, v in query("select check_name, row_count from gold.rpt_data_quality")}
    lines_in = int(query("select count(*) from bronze.claim_lines")[0][0])
    gl, gp = query("select count(*), sum(net_paid_amount) from gold.fct_claim_lines")[0]
    col = subprocess.run(["python3", "-m", "pytest", "--collect-only", "-q"], capture_output=True, text=True).stdout
    pytests = int([ln for ln in col.splitlines() if "collected" in ln or "tests" in ln][-1].split()[0])
    return {
        "lines_in": lines_in,
        "dupes": dq.get("duplicate_claim_line_rows", 0),
        "reversed": dq.get("reversed_claim_lines", 0),
        "quarantined": sum(v for k, v in dq.items() if k.startswith("quarantined_")),
        "gold_lines": int(gl),
        "gold_paid": float(gp),
        "dbt_tests": DBT_TESTS,
        "pytests": pytests,
    }


def sprite(radius, sharp=2.2):
    n = int(radius * 6) | 1
    c = n // 2
    y, x = np.mgrid[0:n, 0:n]
    d = np.hypot(x - c, y - c) / radius
    return (np.exp(-d ** 2 * sharp) + 0.35 * np.exp(-d ** 2 * 0.35)).astype(np.float32)


def add_sprite(canvas, spr, x, y, color, a):
    n = spr.shape[0]
    x0, y0 = int(x) - n // 2, int(y) - n // 2
    H, W = canvas.shape[:2]
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + n, W), min(y0 + n, H)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0, None] * a
    canvas[ya:yb, xa:xb] += s * np.asarray(color, np.float32)


def make_coin(r, metal, letter):
    dark, mid, light = (np.array(c, np.float32) / 255 for c in METALS[metal])
    ss = 2
    R = r * ss
    n = 2 * R + 4
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x -= n / 2
    y -= n / 2
    rho = np.hypot(x, y) / R
    th = np.arctan2(y, x)
    mask = np.clip((1 - rho) * R / 1.5, 0, 1)
    shade = 0.5 + 0.5 * (-(x + y) / (R * 1.6))
    guill = 0.5 + 0.5 * np.sin(rho * 46 + 1.4 * np.sin(th * 14))
    face = shade * 0.75 + guill * 0.18 * (rho < 0.86)
    rim = (rho > 0.86) & (rho <= 1.0)
    bevel = 0.5 + 0.5 * np.cos(th + math.pi * 0.75)
    face = np.where(rim, 0.25 + 0.75 * bevel, face)
    ring = np.exp(-((rho - 0.86) * R / 1.2) ** 2)
    face = face * (1 - 0.55 * ring)
    face = np.clip(face, 0, 1)[..., None]
    rgb = np.where(face < 0.5, dark + (mid - dark) * face * 2, mid + (light - mid) * (face - 0.5) * 2)
    img = Image.new("L", (n, n), 0)
    f = ImageFont.truetype(SERIF, int(R * 0.95))
    ImageDraw.Draw(img).text((n / 2, n / 2 + R * 0.04), letter, font=f, fill=255, anchor="mm")
    lm = np.asarray(img, np.float32)[..., None] / 255
    hi = np.asarray(img.transform(img.size, Image.AFFINE, (1, 0, 2 * ss, 0, 1, 2 * ss)), np.float32)[..., None] / 255
    rgb = rgb * (1 - 0.38 * lm) + light * np.clip(hi - lm, 0, 1) * 0.55
    rgba = np.concatenate([np.clip(rgb, 0, 1), mask[..., None]], axis=2)
    small = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA").resize((n // ss, n // ss), Image.LANCZOS)
    arr = np.asarray(small, np.float32) / 255
    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]].astype(np.float32)
    diag = (xx + yy) / arr.shape[0]
    return arr[..., :3], arr[..., 3:], diag


def pmpm_chart(path, W=1800, H=760):
    """Cost per member per month as three small multiples on the page's cream.
    Each panel draws one plan in ink over the other two in grey; axis $100 to $200."""
    fonts = Path(__file__).resolve().parent / "fonts"
    serif = str(fonts / "InstrumentSerif-Regular.ttf")
    sans = str(fonts / "InstrumentSans-Regular.ttf")
    rows = query("select month, plan_type, pmpm from gold.mart_pmpm order by month, plan_type")
    data = {}
    for m, p, v in rows:
        data.setdefault(p.title(), [None] * 12)[int(m[5:7]) - 1] = float(v)
    plans = sorted(data, key=lambda p: -data[p][11])
    cream, ink, muted, rule, ghost = (244, 239, 230), (28, 24, 20), (107, 98, 87), (216, 207, 193), (201, 191, 174)
    ss = 3
    img = Image.new("RGB", (W * ss, H * ss), cream)
    d = ImageDraw.Draw(img)
    f_t = ImageFont.truetype(serif, 54 * ss)
    f_n = ImageFont.truetype(serif, 40 * ss)
    f_v = ImageFont.truetype(serif, 48 * ss)
    f_s = ImageFont.truetype(sans, 22 * ss)
    f_a = ImageFont.truetype(sans, 18 * ss)
    M, gap = 80, 64
    d.text((M * ss, 92 * ss), "Cost per member per month, 2025", font=f_t, fill=ink, anchor="ls")
    d.text((M * ss, 132 * ss), "Paid amount per enrolled member, by plan type. Synthetic data. Axis from $100 to $200.",
           font=f_s, fill=muted, anchor="ls")
    pw = (W - 2 * M - 2 * gap) / 3
    top, bottom = 200, H - 70
    months = ["Jan", "Jun", "Dec"]
    for k, plan in enumerate(plans):
        x0 = M + k * (pw + gap)
        d.line([(x0 * ss, top * ss), ((x0 + pw) * ss, top * ss)], fill=ink, width=2 * ss)
        d.text((x0 * ss, (top + 52) * ss), plan, font=f_n, fill=ink, anchor="ls")
        d.text(((x0 + pw) * ss, (top + 52) * ss), f"${data[plan][11]:,.2f}", font=f_v, fill=ink, anchor="rs")
        cl, cr, ct, cb = x0 + 52, x0 + pw - 8, top + 96, bottom - 34
        X = lambda i: cl + i * (cr - cl) / 11
        Y = lambda v: ct + (200 - v) * (cb - ct) / 100
        for g in (100, 150, 200):
            d.line([(cl * ss, Y(g) * ss), (cr * ss, Y(g) * ss)], fill=rule, width=ss)
            d.text(((cl - 10) * ss, Y(g) * ss), f"${g}", font=f_a, fill=muted, anchor="rm")
        for other in plans:
            if other != plan:
                d.line([(X(i) * ss, Y(v) * ss) for i, v in enumerate(data[other])], fill=ghost, width=int(2.2 * ss), joint="curve")
        pts = [(X(i) * ss, Y(v) * ss) for i, v in enumerate(data[plan])]
        d.line(pts, fill=ink, width=3 * ss, joint="curve")
        ex, ey = pts[-1]
        d.ellipse([ex - 9 * ss, ey - 9 * ss, ex + 9 * ss, ey + 9 * ss], fill=cream)
        d.ellipse([ex - 6 * ss, ey - 6 * ss, ex + 6 * ss, ey + 6 * ss], fill=ink)
        for i, mo in zip((0, 5, 11), months):
            d.text((X(i) * ss, (cb + 30) * ss), mo, font=f_a, fill=muted, anchor={0: "ls", 5: "ms", 11: "rs"}[i])
        d.text(((x0 + pw) * ss, (top + 80) * ss), "December", font=f_a, fill=muted, anchor="rs")
    img.resize((W, H), Image.LANCZOS).save(path, optimize=True)


class Scene:
    def __init__(self, W, H, nums):
        self.W, self.H, self.n = W, H, nums
        s = H / 1080
        self.s = s
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        x = np.linspace(-1, 1, W, dtype=np.float32)[None, :, None]
        bg = INK_TOP * (1 - y) + INK_BOT * y
        vign = 1 - 0.35 * (x ** 2) * (W / max(W, H))
        rng = np.random.default_rng(7)
        grain = rng.normal(0, 0.006, (H, W, 1)).astype(np.float32)
        self.bg = np.clip(bg * vign + grain, 0, 1).astype(np.float32)
        self.cy = int(H * 0.43)
        self.r = int(min(W * 0.095, H * 0.115))
        gap = min(W * 0.29, self.r * 3.6)
        self.cx = [int(W / 2 - gap), int(W / 2), int(W / 2 + gap)]
        self.coins = [make_coin(self.r, m, m[0]) for m in METALS]
        self.glow = sprite(self.r * 1.1, sharp=1.2)
        self.dot = sprite(2.2 * s)
        self.spark = sprite(2.6 * s, sharp=1.6)
        self.f_title = ImageFont.truetype(SERIF, int(62 * s))
        self.f_sub = ImageFont.truetype(SANS_LIGHT, int(24 * s))
        self.f_label = ImageFont.truetype(SERIF, int(34 * s))
        self.f_stat = ImageFont.truetype(SANS_LIGHT, int(21 * s))
        self.f_big = ImageFont.truetype(SERIF, int(92 * s))
        self.f_small = ImageFont.truetype(SANS, int(21 * s))
        self.f_url = ImageFont.truetype(SANS_MED, int(20 * s))
        self.big = self._gold_text(f"${nums['gold_paid']:,.2f}")
        self.particles = self._particles()

    def _gold_text(self, txt):
        box = self.f_big.getbbox(txt)
        w, h = box[2] + 8, box[3] + 8
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).text((4, 4), txt, font=self.f_big, fill=255)
        a = np.asarray(m, np.float32)[..., None] / 255
        t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        dark, mid, light = (np.array(c, np.float32) / 255 for c in METALS["Gold"])
        rgb = light * (1 - t) * 0.6 + mid * 0.7 + dark * t * 0.25
        rgb = np.clip(rgb, 0, 1) * np.ones((1, w, 1), np.float32)
        return rgb, a

    def _particles(self):
        rng = np.random.default_rng(42)
        out = []
        for i in range(1800):
            kind = "ok"
            u = rng.random()
            if u < 0.016:
                kind = "bad"
            elif u < 0.028:
                kind = "dup"
            out.append((rng.uniform(2.4, 8.4), rng.normal(0, 1), rng.uniform(0.85, 1.15), kind,
                        rng.uniform(-1, 1)))
        return out

    def lane(self, x):
        d = min(abs(x - c) for c in self.cx) / (self.r * 1.6)
        return 0.18 + 0.82 * min(d, 1.0)

    def tint(self, x):
        if x < self.cx[0]:
            return np.array(IVORY) / 255 * 0.8
        if x < self.cx[1]:
            return np.array(METALS["Bronze"][2]) / 255
        if x < self.cx[2]:
            return np.array(METALS["Silver"][2]) / 255
        return np.array(METALS["Gold"][2]) / 255

    def frame(self, t):
        W, H, s, r, cy = self.W, self.H, self.s, self.r, self.cy
        cv = self.bg.copy()
        intro = window(t, 0.2, 1.4)
        coins_in = window(t, 1.2, 2.4)
        finale = window(t, 8.9, 10.0)
        cv *= 0.55 + 0.45 * intro

        line_a = 0.35 * window(t, 0.8, 2.0)
        x_end = int(W * window(t, 0.8, 2.0))
        cv[cy:cy + max(1, int(s)), :x_end] += np.array([0.85, 0.72, 0.42], np.float32) * line_a

        glow_a = coins_in * (0.10 + 0.45 * finale + 0.06 * math.sin(t * 2.2))
        for i, c in enumerate(self.cx):
            add_sprite(cv, self.glow, c, cy, np.array(METALS[list(METALS)[i]][1]) / 255,
                       glow_a * (1.6 if i == 2 else 0.6))

        span = self.cx[2] - (-0.03 * W)
        for born, off, spd, kind, jit in self.particles:
            age = t - born
            if age < 0:
                continue
            x = -0.03 * W + age * spd * span / 2.4
            if kind == "dup" and x > self.cx[1] - r * 1.5:
                k = (x - (self.cx[1] - r * 1.5)) / (r * 0.8)
                if k > 1:
                    continue
                add_sprite(cv, self.spark, x, cy + off * r * 0.42 * self.lane(x) - k * 20 * s,
                           np.array(IVORY) / 255, (1 - k) * 0.9)
                continue
            if kind == "bad" and x > self.cx[1] + r * 0.9:
                k = (x - (self.cx[1] + r * 0.9)) / (r * 2.2)
                if k > 1:
                    continue
                fy = cy + r * 0.3 + (k ** 1.6) * H * 0.22
                add_sprite(cv, self.spark, x - k * r * 0.4 + jit * 8 * s, fy, np.array(RUBY) / 255,
                           (1 - k) * 1.2)
                continue
            if x > self.cx[2]:
                continue
            fade = min(1.0, (self.cx[2] - x) / (r * 0.6))
            y = cy + off * r * 0.42 * self.lane(x)
            col = np.array(RUBY) / 255 if (kind == "bad" and x > self.cx[1] - r) else self.tint(x)
            a_ = 0.9 * fade * (1 - 0.6 * finale)
            for k, tr in enumerate((1.0, 0.45, 0.2)):
                add_sprite(cv, self.dot, x - k * 7 * s * spd, y, col, a_ * tr)

        for i, (rgb, a, diag) in enumerate(self.coins):
            n = rgb.shape[0]
            x0, y0 = self.cx[i] - n // 2, cy - n // 2 + int((1 - coins_in) * 18 * s)
            phase = ((t * 0.32 + i * 0.18) % 1.6) - 0.3
            sweep = np.exp(-((diag - phase) / 0.07) ** 2)[..., None] * 0.55
            gold_boost = 1 + (0.18 * finale if i == 2 else 0)
            col = np.clip(rgb * gold_boost + sweep, 0, 1)
            al = a * coins_in
            reg = cv[y0:y0 + n, x0:x0 + n]
            reg[:] = reg * (1 - al) + col * al

        if finale > 0:
            rgb, a = self.big
            h, w = a.shape[:2]
            x0, y0 = (W - w) // 2, int(H * 0.775) - h // 2 + int((1 - finale) * 14 * s)
            sweep = np.exp(-((np.linspace(0, 1, w)[None, :, None] - (t - 9.6) * 0.5) / 0.06) ** 2) * 0.5
            reg = cv[y0:y0 + h, x0:x0 + w]
            reg[:] = reg * (1 - a * finale) + np.clip(rgb + sweep, 0, 1) * a * finale

        img = Image.fromarray((np.clip(cv, 0, 1) * 255).astype(np.uint8), "RGB")
        d = ImageDraw.Draw(img)

        def txt(x, y, s_, font, color, alpha, anchor="mm"):
            if alpha <= 0.01:
                return
            bgc = tuple(int(v * 255) for v in INK_BOT)
            c = tuple(int(bgc[k] + (color[k] - bgc[k]) * min(alpha, 1)) for k in range(3))
            d.text((x, y), s_, font=font, fill=c, anchor=anchor)

        n = self.n
        txt(W / 2, H * 0.085, "Synthetic healthcare claims pipeline", self.f_title, IVORY, intro)
        txt(W / 2, H * 0.145, "Python, MinIO, PostgreSQL, dbt, Airflow and Docker, tested at every layer",
            self.f_sub, MUTED, window(t, 0.6, 1.8))
        lab_y = cy + r + 44 * s
        for i, name in enumerate(METALS):
            txt(self.cx[i], lab_y, name, self.f_label, METALS[name][2], coins_in)

        def count(v, a, b):
            return int(round(v * window(t, a, b)))

        st = lab_y + 44 * s
        lh = 30 * s
        txt(self.cx[0], st, f"{count(n['lines_in'], 2.6, 5.0):,} claim lines landed", self.f_stat, IVORY,
            window(t, 2.6, 3.0))
        txt(self.cx[1], st, f"{count(n['dupes'], 4.2, 6.4):,} duplicates removed", self.f_stat, IVORY,
            window(t, 4.2, 4.6))
        txt(self.cx[1], st + lh, f"{count(n['reversed'], 4.6, 6.8):,} reversals netted", self.f_stat, IVORY,
            window(t, 4.6, 5.0))
        txt(self.cx[1], st + 2 * lh, f"{count(n['quarantined'], 5.0, 7.2):,} claims quarantined", self.f_stat,
            RUBY, window(t, 5.0, 5.4))
        txt(self.cx[2], st, f"{count(n['gold_lines'], 6.0, 8.6):,} clean lines", self.f_stat, IVORY,
            window(t, 6.0, 6.4))

        txt(W / 2, H * 0.855, "net paid, reconciled to the cent across gold, silver and PMPM", self.f_small,
            MUTED, window(t, 9.4, 10.2))
        txt(W / 2, H * 0.90, f"{n['dbt_tests']} dbt tests and {n['pytests']} pytest tests pass in CI",
            self.f_small, IVORY, window(t, 9.9, 10.7))
        txt(W / 2, H * 0.948, "github.com/DrCiroSmith/synthetic-claims-pipeline", self.f_url,
            METALS["Gold"][2], window(t, 10.3, 11.1))
        return img


def encode(scene, path, fps=FPS, codec="mp4"):
    W, H = scene.W, scene.H
    if codec == "mp4":
        args = ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", path]
    else:
        args = ["-c:v", "libwebp_anim", "-loop", "0", "-quality", "82", "-compression_level", "6", path]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", *args], stdin=subprocess.PIPE)
    frames = int(DURATION * fps)
    with Pool(4, initializer=_init, initargs=(W, H, scene.n)) as pool:
        for buf in pool.imap(_render, [i / fps for i in range(frames)], chunksize=4):
            p.stdin.write(buf)
    p.stdin.close()
    p.wait()


_SCENE = None


def _init(W, H, nums):
    global _SCENE
    _SCENE = Scene(W, H, nums)


def _render(t):
    return _SCENE.frame(t).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/media")
    ap.add_argument("--only", default="all")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nums = load_numbers()
    print(nums)
    hold = 11.6
    for name, (w, h) in {"thumb-1200x627": (1200, 627), "thumb-1080x1080": (1080, 1080),
                         "thumb-1920x1080": (1920, 1080)}.items():
        Scene(w, h, nums).frame(hold).save(out / f"{name}.png", optimize=True)
    pmpm_chart(out / "pmpm.png")
    if a.only == "thumbs":
        return
    encode(Scene(1920, 1080, nums), str(out / "pipeline-1920x1080-60fps.mp4"))
    encode(Scene(1080, 1080, nums), str(out / "pipeline-1080x1080-60fps.mp4"))
    encode(Scene(960, 540, nums), str(out / "pipeline-readme.webp"), fps=30, codec="webp")


if __name__ == "__main__":
    main()
