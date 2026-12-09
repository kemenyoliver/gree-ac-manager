"""Generate the app icons and favicon (thermostat dial motif). Requires Pillow.
App-ikonok és favicon generálása (termosztát-tárcsa motívum, a webapp tárcsájához illeszkedve).

    .venv\\Scripts\\python.exe tools/make_icons.py

Output / Kimenet (web/icons/, web/): icon-192.png, icon-512.png, icon-512-maskable.png, apple-touch-icon.png,
favicon-32.png, favicon.svg
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "web" / "icons"

BG_TOP, BG_BOT = (30, 41, 74), (11, 17, 33)          # sötét éjkék színátmenet
TRACK = (255, 255, 255, 38)                           # halvány ív-pálya
ARC_FROM, ARC_MID, ARC_TO = (56, 189, 248), (167, 139, 250), (249, 115, 22)  # hideg -> fűtés
A0, A1, A_END = 135.0, 405.0, 345.0                   # 270°-os tárcsa (alul nyitott), kitöltés eddig
SS = 4                                                # szuperszemplázás az élsimításhoz


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def arc_color(t):
    return lerp(ARC_FROM, ARC_MID, t / 0.5) if t < 0.5 else lerp(ARC_MID, ARC_TO, (t - 0.5) / 0.5)


def render(size: int, *, rounded: bool, inset: float) -> Image.Image:
    """inset: a tárcsa sugara a kép méretéhez képest (maskable-nél kisebb a biztonsági zóna miatt)."""
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # háttér: függőleges színátmenet
    bg = Image.new("RGBA", (S, S))
    px = bg.load()
    for y in range(S):
        c = lerp(BG_TOP, BG_BOT, y / (S - 1)) + (255,)
        for x in range(S):
            px[x, y] = c
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    if rounded:
        md.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.225), fill=255)
    else:
        md.rectangle([0, 0, S, S], fill=255)
    img.paste(bg, (0, 0), mask)

    cx = cy = S / 2
    cy += S * 0.02                                   # optikai középre igazítás (alul nyitott ív)
    r = S * inset
    w = S * inset * 0.26                             # ív vastagsága
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def dot(angle, rad, fill):
        a = math.radians(angle)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=fill)

    steps = int(S * 1.2)
    for i in range(steps + 1):                       # pálya
        dot(A0 + (A1 - A0) * i / steps, w / 2, TRACK)
    for i in range(steps + 1):                       # színátmenetes kitöltés
        t = i / steps
        dot(A0 + (A_END - A0) * t, w / 2, arc_color(t) + (255,))

    # gomb az ív végén: lágy árnyék + fehér kör + narancs belső pont
    a = math.radians(A_END)
    kx, ky = cx + r * math.cos(a), cy + r * math.sin(a)
    kr = w * 0.78
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([kx - kr, ky - kr + w * 0.12, kx + kr, ky + kr + w * 0.12], fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(w * 0.25))
    layer = Image.alpha_composite(shadow, layer)
    d = ImageDraw.Draw(layer)
    d.ellipse([kx - kr, ky - kr, kx + kr, ky + kr], fill=(255, 255, 255, 255))
    ir = kr * 0.42
    d.ellipse([kx - ir, ky - ir, kx + ir, ky + ir], fill=ARC_TO + (255,))

    # középen kis "lég-hullám" jel (klíma), csak nagyobb méreteken
    if size >= 120:
        lw = max(2, int(w * 0.34))
        for k, yoff in enumerate((-0.22, 0.0, 0.22)):
            y0 = cy + r * yoff
            pts = []
            for j in range(41):
                x = cx - r * 0.42 + (r * 0.84) * j / 40
                pts.append((x, y0 + math.sin(j / 40 * 2 * math.pi + k * 0.9) * r * 0.06))
            d.line(pts, fill=(255, 255, 255, 235 if k == 1 else 150), width=lw, joint="curve")
            for p in (pts[0], pts[-1]):
                d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2],
                          fill=(255, 255, 255, 235 if k == 1 else 150))

    img = Image.alpha_composite(img, Image.composite(layer, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask))
    return img.resize((size, size), Image.LANCZOS)


SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e294a"/><stop offset="1" stop-color="#0b1121"/></linearGradient>
    <linearGradient id="arc" x1="0" y1="1" x2="1" y2="0.2"><stop offset="0" stop-color="#38bdf8"/><stop offset=".5" stop-color="#a78bfa"/><stop offset="1" stop-color="#f97316"/></linearGradient>
  </defs>
  <rect width="64" height="64" rx="14.4" fill="url(#bg)"/>
  <path d="{track}" fill="none" stroke="#fff" stroke-opacity=".15" stroke-width="6.2" stroke-linecap="round"/>
  <path d="{arc}" fill="none" stroke="url(#arc)" stroke-width="6.2" stroke-linecap="round"/>
  <circle cx="{kx:.2f}" cy="{ky:.2f}" r="4.8" fill="#fff"/><circle cx="{kx:.2f}" cy="{ky:.2f}" r="2" fill="#f97316"/>
</svg>
"""


def svg() -> str:
    cx, cy, r = 32, 33.3, 20

    def p(a):
        a = math.radians(a)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    def path(a0, a1):
        (x0, y0), (x1, y1) = p(a0), p(a1)
        return f"M{x0:.2f},{y0:.2f} A{r},{r} 0 {1 if a1 - a0 > 180 else 0} 1 {x1:.2f},{y1:.2f}"

    kx, ky = p(A_END)
    return SVG.format(track=path(A0, A1), arc=path(A0, A_END), kx=kx, ky=ky)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render(512, rounded=True, inset=0.30).save(OUT / "icon-512.png")
    render(192, rounded=True, inset=0.30).save(OUT / "icon-192.png")
    render(512, rounded=False, inset=0.25).save(OUT / "icon-512-maskable.png")        # 80%-os biztonsági zóna
    render(180, rounded=False, inset=0.29).convert("RGB").save(OUT / "apple-touch-icon.png")  # iOS maga kerekít
    render(32, rounded=True, inset=0.31).save(OUT / "favicon-32.png")
    (BASE / "web" / "favicon.svg").write_text(svg(), encoding="utf-8")
    print("icons done / ikonok kész:", ", ".join(p.name for p in sorted(OUT.glob("*.png"))), "+ favicon.svg")


if __name__ == "__main__":
    main()
