#!/usr/bin/env python3
"""Buduje sitemap.xml ze stron w repo.

- Bierze wszystkie index.html (PL i EN) z wyjątkiem stron noindex, /dziekujemy i przekierowań z vercel.json.
- Dodaje /zamow i /zamow/en (konfigurator w osobnym projekcie).
- Adres = canonical: bez ukośnika na końcu, z wyjątkiem https://uniforno.pl/.
- lastmod czyta z scripts/seo-lastmod.json (adres -> data RRRR-MM-DD).
  Datę zmieniasz ręcznie tylko przy istotnej zmianie treści głównej, danych strukturalnych
  albo ważnych linków. Sama zmiana menu lub stopki nie zmienia daty.

Użycie: python3 scripts/build-sitemap.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMENA = "https://uniforno.pl"
DODATKOWE = ["/zamow", "/zamow/en"]
POMIJANE = {"/dziekujemy", "/en/dziekujemy"}
KATALOGI_POMIJANE = ("_preview", ".git", "scripts", ".claude", "node_modules")


def adres(rel):
    u = "/" + rel[: -len("index.html")].rstrip("/")
    return "/" if u == "/" or u == "" else u


def strony():
    with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as f:
        przekierowania = {r["source"] for r in json.load(f).get("redirects", [])}
    wynik = []
    for kat, _, nazwy in os.walk(ROOT):
        rel_kat = os.path.relpath(kat, ROOT)
        if rel_kat.startswith(KATALOGI_POMIJANE) or "index.html" not in nazwy:
            continue
        rel = os.path.normpath(os.path.join(rel_kat, "index.html"))
        u = adres(rel if rel != "index.html" else "index.html")
        if u in POMIJANE or u in przekierowania:
            continue
        with open(os.path.join(kat, "index.html"), encoding="utf-8") as f:
            t = f.read()
        m = re.search(r'<meta name="robots" content="([^"]*)"', t)
        if m and "noindex" in m.group(1):
            continue
        can = re.search(r'<link rel="canonical" href="([^"]*)"', t)
        loc = DOMENA + "/" if u == "/" else DOMENA + u
        if not can or can.group(1) != loc:
            sys.exit(f"{rel}: canonical {can.group(1) if can else 'brak'} różni się od {loc}")
        wynik.append(u)
    return sorted(wynik, key=lambda u: (u.startswith("/en"), u != "/", u != "/en", u)) + DODATKOWE


def main():
    with open(os.path.join(ROOT, "scripts", "seo-lastmod.json"), encoding="utf-8") as f:
        daty = json.load(f)
    adresy = strony()
    brak = [u for u in adresy if u not in daty]
    if brak:
        sys.exit("Brak daty w scripts/seo-lastmod.json dla: " + ", ".join(brak))
    linie = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in adresy:
        loc = DOMENA + "/" if u == "/" else DOMENA + u
        linie.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{daty[u]}</lastmod>\n  </url>")
    linie.append("</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(linie))
    print(f"sitemap.xml: {len(adresy)} adresów")


if __name__ == "__main__":
    main()
