#!/usr/bin/env python3
"""Generuje komplet faviconów Uniforno z jednego pliku źródłowego favicon-zrodlo.svg.

    python3 narzedzia/favicon/generuj.py            # zapisuje pliki w katalogu głównym serwisu
    python3 narzedzia/favicon/generuj.py --out DIR  # albo w innym katalogu (np. do podglądu)

Wymaga tylko Pillow. Rozmiary 16 i 32 px powstają z rysunków #znak-16 i #znak-32,
wszystkie pozostałe z wzorca #znak. favicon.svg jest responsywny: przy renderowaniu
do 20 px pokazuje rysunek 16 px, do 40 px rysunek 32 px, powyżej wzorzec.

Favicony (svg, ico, 16/32 png) mają zaokrąglone tło (rx prostokąta #tlo) z przezroczystymi
narożnikami; apple-touch-icon i ikony 192/512 zostają pełnym, nieprzezroczystym kwadratem.
"""
import argparse
import json
import math
import os
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

TU = os.path.dirname(os.path.abspath(__file__))
NS = {"s": "http://www.w3.org/2000/svg"}
KOLOR_STRONY = "#f5f2eb"  # --paper: tło strony i pasek motywu w site.webmanifest


# --- ścieżki SVG -------------------------------------------------------------------------

_TOKEN = re.compile(r"([MmLlHhVvCcSsQqTtZz])|(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")


def parse_path(d, kroki=24):
    """Ścieżka SVG (M L H V C S Q T Z, bezwzględne i względne) -> lista konturów z punktami."""
    toks = [(c, float(n) if n else None) for c, n in _TOKEN.findall(d)]
    kontury, cur = [], []
    x = y = sx = sy = 0.0
    last = None
    cmd = None
    i = 0

    def nums(k):
        nonlocal i
        vals = [toks[i + j][1] for j in range(k)]
        i += k
        return vals

    def cubic(p0, p1, p2, p3):
        for s in range(1, kroki + 1):
            t = s / kroki
            m = 1 - t
            cur.append((m**3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t**3 * p3[0],
                        m**3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t**3 * p3[1]))

    def quad(p0, p1, p2):
        for s in range(1, kroki + 1):
            t = s / kroki
            m = 1 - t
            cur.append((m * m * p0[0] + 2 * m * t * p1[0] + t * t * p2[0],
                        m * m * p0[1] + 2 * m * t * p1[1] + t * t * p2[1]))

    while i < len(toks):
        c, _ = toks[i]
        if c:
            cmd = c
            i += 1
            if cmd in "Zz":
                if cur:
                    kontury.append(cur)
                cur = []
                x, y = sx, sy
                last = None
                continue
        elif cmd is None:
            raise ValueError("ścieżka musi zaczynać się od polecenia")
        rel = cmd.islower()
        C = cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if C == "M":
            px, py = nums(2)
            if cur:
                kontury.append(cur)
            x, y = sx, sy = ox + px, oy + py
            cur = [(x, y)]
            cmd = "l" if rel else "L"  # kolejne pary po M to linie
            last = None
        elif C == "L":
            px, py = nums(2)
            x, y = ox + px, oy + py
            cur.append((x, y))
            last = None
        elif C == "H":
            x = ox + nums(1)[0]
            cur.append((x, y))
            last = None
        elif C == "V":
            y = oy + nums(1)[0]
            cur.append((x, y))
            last = None
        elif C in "CS":
            if C == "C":
                a, b, c2, d2, e, f = nums(6)
                p1 = (ox + a, oy + b)
            else:
                c2, d2, e, f = nums(4)
                p1 = (2 * x - last[1][0], 2 * y - last[1][1]) if last and last[0] == "C" else (x, y)
            p2, p3 = (ox + c2, oy + d2), (ox + e, oy + f)
            cubic((x, y), p1, p2, p3)
            last = ("C", p2)
            x, y = p3
        elif C in "QT":
            if C == "Q":
                a, b, e, f = nums(4)
                p1 = (ox + a, oy + b)
            else:
                e, f = nums(2)
                p1 = (2 * x - last[1][0], 2 * y - last[1][1]) if last and last[0] == "Q" else (x, y)
            p2 = (ox + e, oy + f)
            quad((x, y), p1, p2)
            last = ("Q", p1)
            x, y = p2
        else:
            raise ValueError("nieobsługiwane polecenie ścieżki: " + cmd)
    if cur:
        kontury.append(cur)
    return kontury


# --- rasteryzacja ------------------------------------------------------------------------

def _wypelnij(w, h, kontury):
    """Wypełnienie even-odd liniami skanowania, próbkowane w środkach pikseli, więc krawędź
    leżąca dokładnie na x = 4 pokrywa piksele 0..3 i nic więcej (ostre krawędzie 16/32 px)."""
    rows = [[] for _ in range(h)]
    for k in kontury:
        for (x0, y0), (x1, y1) in zip(k, k[1:] + k[:1]):
            if y0 == y1:
                continue
            lo, hi = min(y0, y1), max(y0, y1)
            a = (x1 - x0) / (y1 - y0)
            for r in range(max(0, math.ceil(lo - 0.5)), min(h - 1, math.ceil(hi - 0.5) - 1) + 1):
                rows[r].append(x0 + (r + 0.5 - y0) * a)
    buf = bytearray(w * h)
    for r, xs in enumerate(rows):
        xs.sort()
        for xa, xb in zip(xs[0::2], xs[1::2]):
            c0, c1 = max(0, math.ceil(xa - 0.5)), min(w, math.ceil(xb - 0.5))
            if c1 > c0:
                buf[r * w + c0:r * w + c1] = b"\xff" * (c1 - c0)
    return Image.frombytes("L", (w, h), bytes(buf))


def maska(rozmiar, kontury, obrys=0.0):
    """Pokrycie (0–255) kształtu z opcjonalnym obrysem o zaokrąglonych narożach, z nadpróbkowaniem."""
    ss = max(4, min(16, 4096 // rozmiar))
    duza = _wypelnij(rozmiar * ss, rozmiar * ss, [[(x * ss, y * ss) for x, y in k] for k in kontury])
    if obrys > 0:
        dr = ImageDraw.Draw(duza)
        sw = obrys * ss
        r = sw / 2
        for k in kontury:
            pts = [(x * ss - 0.5, y * ss - 0.5) for x, y in k + k[:1]]  # Pillow rysuje wokół środków pikseli
            dr.line(pts, fill=255, width=max(1, round(sw)), joint="curve")
            for x, y in pts:
                dr.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return duza.reduce(ss)


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# --- źródło i rysowanie ------------------------------------------------------------------

def wczytaj_zrodlo(sciezka):
    root = ET.parse(sciezka).getroot()
    znaki = {}
    for sym in root.iterfind(".//s:symbol", NS):
        p = sym.find("s:path", NS)
        znaki[sym.get("id")] = {"d": p.get("d"), "pole": float(sym.get("viewBox").split()[2]),
                                "obrys": float(p.get("stroke-width", 0))}
    rect = root.find(".//s:rect[@id='tlo']", NS)
    znak = root.find(".//s:g[@id='kolor-znaku']", NS).get("fill")
    return znaki, rect.get("fill"), znak, float(rect.get("rx", 0))


def zaokraglony_prostokat(s, r):
    """Kontur kwadratu s×s z narożnikami o promieniu r (łuki jako krzywe Béziera)."""
    c = r * 0.5523
    return (f"M{r} 0H{s - r}C{s - r + c} 0 {s} {r - c} {s} {r}V{s - r}C{s} {s - r + c} {s - r + c} {s} {s - r} {s}"
            f"H{r}C{r - c} {s} 0 {s - r + c} 0 {s - r}V{r}C0 {r - c} {r - c} 0 {r} 0Z")


def rysuj(sym, rozmiar, tlo, znak, rx=0.0):
    """rx = 0: pełny kwadrat RGB. rx > 0 (w jednostkach pola 512): RGBA z przezroczystymi narożnikami."""
    k = rozmiar / sym["pole"]
    kontury = [[(x * k, y * k) for x, y in kont] for kont in parse_path(sym["d"])]
    litera = maska(rozmiar, kontury, sym["obrys"] * k)
    if not rx:
        img = Image.new("RGB", (rozmiar, rozmiar), rgb(tlo))
        img.paste(Image.new("RGB", img.size, rgb(znak)), (0, 0), litera)
        return img
    # przezroczyste piksele niosą kolor tła (alpha 0), żeby skalowanie nie dawało ciemnej obwódki
    img = Image.new("RGBA", (rozmiar, rozmiar), rgb(tlo) + (0,))
    tlo_img = Image.new("RGBA", img.size, rgb(tlo) + (255,))
    tlo_img.putalpha(maska(rozmiar, parse_path(zaokraglony_prostokat(rozmiar, rx * rozmiar / 512))))
    img = Image.alpha_composite(img, tlo_img)
    znak_img = Image.new("RGBA", img.size, rgb(znak) + (255,))
    znak_img.putalpha(litera)
    return Image.alpha_composite(img, znak_img)


def svg_responsywny(znaki, tlo, znak, rx):
    m, p32, p16 = znaki["znak"], znaki["znak-32"], znaki["znak-16"]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            '<style>.p32,.p16{display:none}'
            '@media (max-width:40px){.m{display:none}.p32{display:inline}}'
            '@media (max-width:20px){.p32{display:none}.p16{display:inline}}</style>'
            f'<rect width="512" height="512" rx="{rx:g}" fill="{tlo}"/>'
            f'<g fill="{znak}">'
            f'<path class="m" d="{m["d"]}" stroke="{znak}" stroke-width="{m["obrys"]:g}" stroke-linejoin="round"/>'
            f'<path class="p32" transform="scale({512 / p32["pole"]:g})" d="{p32["d"]}"/>'
            f'<path class="p16" transform="scale({512 / p16["pole"]:g})" d="{p16["d"]}"/>'
            '</g></svg>\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--zrodlo", default=os.path.join(TU, "favicon-zrodlo.svg"))
    ap.add_argument("--out", default=os.path.abspath(os.path.join(TU, "..", "..")))
    a = ap.parse_args()

    znaki, tlo, znak, rx = wczytaj_zrodlo(a.zrodlo)
    os.makedirs(a.out, exist_ok=True)
    out = lambda nazwa: os.path.join(a.out, nazwa)

    # favicony: zaokrąglone tło z przezroczystymi narożnikami
    px16 = rysuj(znaki["znak-16"], 16, tlo, znak, rx)
    px32 = rysuj(znaki["znak-32"], 32, tlo, znak, rx)
    ico48 = rysuj(znaki["znak"], 48, tlo, znak, rx)
    # ikony ekranu głównego (iOS, Android) i stary favicon.png: pełny kwadrat bez przezroczystości
    wzor = {s: rysuj(znaki["znak"], s, tlo, znak) for s in (180, 192, 512)}

    px16.save(out("favicon-16x16.png"), optimize=True)
    px32.save(out("favicon-32x32.png"), optimize=True)
    wzor[180].save(out("apple-touch-icon.png"), optimize=True)
    wzor[192].save(out("favicon-192x192.png"), optimize=True)
    wzor[512].save(out("favicon-512x512.png"), optimize=True)
    wzor[512].save(out("favicon.png"), optimize=True)
    ico48.save(out("favicon.ico"), format="ICO", sizes=[(16, 16), (32, 32), (48, 48)],
               append_images=[px16, px32])
    with open(out("favicon.svg"), "w") as fh:
        fh.write(svg_responsywny(znaki, tlo, znak, rx))
    manifest = {
        "name": "Uniforno",
        "short_name": "Uniforno",
        "icons": [
            {"src": "/favicon-192x192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
            {"src": "/favicon-512x512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
        "theme_color": KOLOR_STRONY,
        "background_color": KOLOR_STRONY,
        "display": "browser",
    }
    with open(out("site.webmanifest"), "w") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("Zapisano komplet faviconów w", a.out)


if __name__ == "__main__":
    main()
