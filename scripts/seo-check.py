#!/usr/bin/env python3
"""Kontrola SEO całego serwisu (etap 4.1 zlecenia SEO).

Sprawdza wszystkie strony index.html (oraz 404.html) poza _preview/ i kończy się kodem 1,
jeśli coś nie przechodzi. Mapa fraz i wyjątki: scripts/seo-keywords.json.

Użycie: python3 scripts/seo-check.py
Nazwisko właściciela do sprawdzenia bierze ze zmiennej UNIFORNO_WLASCICIEL albo z
../uniforno-panel/panel-data.json (company.name). Jeśli żadnego nie ma, ten punkt pomija.
"""
import html as _h
import itertools
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = "https://uniforno.pl"
POMIJANE_KAT = ("_preview", ".git", "scripts", ".claude", "node_modules")
ZAKAZANE_LD = {"FAQPage", "Product", "AggregateRating"}

bledy = []


def blad(adres, tekst):
    bledy.append(f"{adres}: {tekst}")


def czytaj(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def adres_pliku(rel):
    if rel == "404.html":
        return "/404"
    u = "/" + rel[: -len("index.html")].rstrip("/")
    return "/" if u in ("/", "") else u


def bazowy(u):
    return "/" if u == "/en" else (u[3:] if u.startswith("/en/") else u)


def jezyk(u):
    return "en" if u == "/en" or u.startswith("/en/") else "pl"


def pelny(u):
    return D + "/" if u == "/" else D + u


def tekst(s):
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", _h.unescape(s).replace(" ", " ")).strip()


def norm(s):
    return re.sub(r"\s+", " ", s.lower().replace(" ", " ")).strip()


def tresc_glowna(t):
    b = t[t.find("<body"):]
    for wz in [r"<script[\s\S]*?</script>", r"<style[\s\S]*?</style>", r"<nav[\s\S]*?</nav>",
               r'<div class="mobile-menu"[\s\S]*?\n</div>', r"<footer[\s\S]*?</footer>", r"<form[\s\S]*?</form>",
               r'<div id="cookie-banner"[\s\S]*?</div>\s*</div>\s*</div>', r'<div class="okruszki"[\s\S]*?</div>']:
        b = re.sub(wz, " ", b)
    return b


def slowa(t):
    return re.findall(r"[0-9a-ząćęłńóśźż]+", _h.unescape(re.sub(r"<[^>]+>", " ", tresc_glowna(t))).lower())


def strony():
    wynik = {}
    for kat, _, nazwy in os.walk(ROOT):
        rel_kat = os.path.relpath(kat, ROOT)
        if rel_kat.startswith(POMIJANE_KAT):
            continue
        for n in nazwy:
            if n == "index.html" or (rel_kat == "." and n == "404.html"):
                rel = os.path.normpath(os.path.join(rel_kat, n))
                wynik[adres_pliku(rel)] = czytaj(os.path.join(ROOT, rel))
    return wynik


def istnieje_strona(u):
    if u == "/":
        return os.path.exists(os.path.join(ROOT, "index.html"))
    return os.path.exists(os.path.join(ROOT, u.strip("/"), "index.html"))


def main():
    cfg = json.loads(czytaj(os.path.join(ROOT, "scripts", "seo-keywords.json")))
    vercel = json.loads(czytaj(os.path.join(ROOT, "vercel.json")))
    przekierowania = {r["source"] for r in vercel.get("redirects", [])}
    S = strony()

    def meta(t, nazwa, attr="name"):
        m = re.search(rf'<meta {attr}="{re.escape(nazwa)}" content="([^"]*)"', t)
        return _h.unescape(m.group(1)) if m else None

    def link_rel(t, rel):
        m = re.search(rf'<link rel="{rel}" href="([^"]*)"', t)
        return m.group(1) if m else None

    def hreflangi(t):
        return dict(re.findall(r'<link rel="alternate" hreflang="([^"]*)" href="([^"]*)"', t))

    indeksowane = {}
    for u, t in S.items():
        r = meta(t, "robots")
        if not (r and "noindex" in r):
            indeksowane[u] = t

    # --- Indeksowane strony ---
    tytuly, opisy, h1s = {"pl": {}, "en": {}}, {}, {"pl": {}, "en": {}}
    for u, t in indeksowane.items():
        lang = jezyk(u)
        h1 = re.findall(r"<h1[\s>][\s\S]*?</h1>", t)
        if len(h1) != 1:
            blad(u, f"liczba H1 = {len(h1)}")
        else:
            h1s[lang].setdefault(norm(tekst(h1[0])), []).append(u)
        ti = re.findall(r"<title>([\s\S]*?)</title>", t)
        if len(ti) != 1:
            blad(u, "brak <title> albo więcej niż jeden")
            continue
        tytul = _h.unescape(ti[0]).strip()
        if len(tytul) > 60:
            blad(u, f"tytuł ma {len(tytul)} znaków (> 60)")
        tytuly[lang].setdefault(tytul, []).append(u)
        opis = meta(t, "description")
        if not opis or not (120 <= len(opis) <= 160):
            blad(u, f"opis ma {len(opis) if opis else 0} znaków (wymagane 120-160)")
        elif opis in opisy:
            blad(u, f"opis taki sam jak na {opisy[opis]}")
        else:
            opisy[opis] = u
        can = link_rel(t, "canonical")
        if can != pelny(u):
            blad(u, f"canonical {can} zamiast {pelny(u)}")
        hl = hreflangi(t)
        b = bazowy(u)
        pl_u, en_u = b, ("/en" if b == "/" else "/en" + b)
        oczek = {"pl": pelny(pl_u), "en": pelny(en_u), "x-default": pelny(pl_u)}
        if hl != oczek:
            blad(u, f"hreflang {hl} zamiast {oczek}")
        else:
            drugi = en_u if lang == "pl" else pl_u
            if drugi not in S or hreflangi(S[drugi]) != oczek:
                blad(u, f"hreflang nie jest wzajemny ({drugi})")
        for p in ("og:title", "og:description", "og:image", "og:url"):
            if not meta(t, p, "property"):
                blad(u, f"brak {p}")
        if meta(t, "og:url", "property") and meta(t, "og:url", "property") != can:
            blad(u, "og:url różni się od canonical")
        m = re.search(r'<html lang="([^"]*)"', t)
        if not m or m.group(1) != lang:
            blad(u, f'lang="{m.group(1) if m else ""}" zamiast {lang}')
        for s, nazwa in ((tytul, "tytule"), (opis or "", "opisie"), (tekst(h1[0]) if len(h1) == 1 else "", "H1")):
            if re.search("[—–]", s):
                blad(u, f"długi myślnik w {nazwa}")
    for lang in ("pl", "en"):
        for k, v in tytuly[lang].items():
            if len(v) > 1:
                blad(", ".join(v), f"ten sam tytuł: {k}")
        if lang == "en":
            for k, v in h1s[lang].items():
                if len(v) > 1:
                    blad(", ".join(v), f"ten sam H1: {k}")

    # --- Przekierowania, linki, obrazki, JSON-LD, treści ---
    zle_cele = set(przekierowania)
    wlasciciel = os.environ.get("UNIFORNO_WLASCICIEL")
    if not wlasciciel:
        pd = os.path.join(os.path.dirname(ROOT), "uniforno-panel", "panel-data.json")
        if os.path.exists(pd):
            wlasciciel = json.loads(czytaj(pd)).get("company", {}).get("name")
    tokeny_wl = [x for x in re.split(r"[\s,]+", wlasciciel or "") if len(x) > 3 and x.lower() != "uniforno"]
    if not tokeny_wl:
        print("Uwaga: brak danych właściciela, pomijam sprawdzenie nazwiska.")

    for u, t in S.items():
        b = bazowy(u)
        for wz in (r'<link rel="canonical" href="([^"]*)"', r'<link rel="alternate" hreflang="[^"]*" href="([^"]*)"',
                   r'<meta property="og:url" content="([^"]*)"', r'href="([^"]*)"'):
            for h in re.findall(wz, t):
                if h.startswith(D):
                    h = h[len(D):] or "/"
                if not h.startswith("/") or h.startswith("//"):
                    continue
                sciezka = h.split("#")[0].split("?")[0] or "/"
                if sciezka in zle_cele:
                    blad(u, f"link do przekierowania {h}")
                    continue
                if sciezka != "/" and sciezka.endswith("/"):
                    blad(u, f"link z ukośnikiem na końcu {h}")
                    continue
                if sciezka == "/zamow" or sciezka.startswith("/zamow/") or sciezka.startswith("/zamow?"):
                    continue
                if re.search(r"\.[a-z0-9]+$", sciezka):
                    if not os.path.exists(os.path.join(ROOT, sciezka.lstrip("/"))):
                        blad(u, f"plik nie istnieje: {h}")
                elif not istnieje_strona(sciezka):
                    blad(u, f"link do nieistniejącej strony: {h}")
        if 'href="#"' in t:
            blad(u, 'link href="#"')
        for img in re.findall(r"<img\b[^>]*>", t):
            for a in ("alt", "width", "height"):
                if not re.search(rf'\s{a}="', img):
                    blad(u, f"<img> bez {a}: {img[:80]}")
        for blok in re.findall(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>', t):
            try:
                dane = json.loads(blok)
            except ValueError as e:
                blad(u, f"JSON-LD nie parsuje się: {e}")
                continue
            typy = set(re.findall(r'"@type":\s*"([^"]+)"', json.dumps(dane)))
            if '"aggregateRating"' in json.dumps(dane):
                typy.add("AggregateRating")
            zakazane = typy & ZAKAZANE_LD
            if zakazane == {"FAQPage"} and u in cfg["faqpage_sprzed_zlecenia"]:
                zakazane = set()
            if zakazane:
                blad(u, f"niedozwolony typ JSON-LD: {', '.join(sorted(zakazane))}")

        # nowe i zmienione strony
        polityka = u in cfg["polityka_prywatnosci"]
        widoczny = re.sub(r"<script(?![^>]*ld\+json)[\s\S]*?</script>|<style[\s\S]*?</style>", " ", t)
        if u not in cfg["wpis_o_cenach"] and not polityka:
            kwoty = re.findall(r"\d[\d\s.,]*\s?(?:zł|PLN|EUR)\b|\d[\d\s.,]*\s?€|€\s?\d", tekst(widoczny))
            if kwoty:
                blad(u, f"kwota: {kwoty[:3]}")
        if not polityka and re.search(r"\bnetto\b", widoczny, re.I):
            blad(u, 'słowo "netto"')
        if re.search(r"zaliczk|dopłat", widoczny, re.I):
            blad(u, 'słowo "zaliczka" albo "dopłata"')
        if not polityka:
            for tok in tokeny_wl:
                if tok in widoczny:
                    blad(u, "nazwisko właściciela")
                    break
            for h in re.findall(r'href="([^"]*)"', t):
                if re.search(r"(facebook|instagram)\.com", h, re.I):
                    blad(u, f"link do mediów społecznościowych: {h}")
        if b in cfg["nowe_teksty"] and re.search("[—–]", tekst(tresc_glowna(t))):
            blad(u, "długi myślnik w nowym tekście")

    # --- Kanibalizacja (strony PL) ---
    pl_ind = {u: t for u, t in indeksowane.items() if jezyk(u) == "pl"}
    tyt = {u: norm(_h.unescape(re.search(r"<title>([\s\S]*?)</title>", t).group(1))) for u, t in pl_ind.items()}
    h1 = {u: norm(tekst(re.search(r"<h1[\s>][\s\S]*?</h1>", t).group(0))) for u, t in pl_ind.items()}
    for u, fraza in cfg["frazy"].items():
        f = norm(fraza)
        if u not in pl_ind:
            blad(u, "strona z mapy fraz nie jest indeksowana")
            continue
        if f not in tyt[u]:
            blad(u, f'fraza "{fraza}" nie występuje w tytule')
        if u not in cfg["tylko_tytul"] and f not in h1[u]:
            blad(u, f'fraza "{fraza}" nie występuje w H1')
        for inny in pl_ind:
            if inny == u:
                continue
            if f in tyt[inny] or (inny not in cfg["tylko_tytul"] and f in h1[inny]):
                blad(inny, f'fraza "{fraza}" (strona {u}) w tytule lub H1')

    # --- Duplikaty treści ---
    sz = {}
    for u, t in S.items():
        w = slowa(t)
        sz[u] = {tuple(w[i:i + 5]) for i in range(len(w) - 4)}
    for a, b in itertools.combinations(sorted(sz), 2):
        if bazowy(a) == bazowy(b) or not sz[a] or not sz[b]:
            continue
        j = len(sz[a] & sz[b]) / len(sz[a] | sz[b])
        if j >= 0.5:
            blad(f"{a} ~ {b}", f"podobieństwo treści {j:.2f} (>= 0,5)")

    # --- sitemap.xml ---
    p = os.path.join(ROOT, "sitemap.xml")
    if not os.path.exists(p):
        blad("sitemap.xml", "brak pliku")
    else:
        sm = czytaj(p)
        wpisy = re.findall(r"<url>\s*<loc>([^<]*)</loc>\s*(?:<lastmod>([^<]*)</lastmod>)?", sm)
        daty = json.loads(czytaj(os.path.join(ROOT, "scripts", "seo-lastmod.json")))
        oczek = {pelny(u) for u in indeksowane if u != "/404"} | {D + "/zamow", D + "/zamow/en"}
        jest = {loc for loc, _ in wpisy}
        for loc in sorted(oczek - jest):
            blad("sitemap.xml", f"brak {loc}")
        for loc in sorted(jest - oczek):
            blad("sitemap.xml", f"nadmiarowy adres {loc}")
        for loc, lm in wpisy:
            u = loc[len(D):] or "/"
            if u != "/":
                u = u.rstrip("/") if not loc.endswith("/") else u
            if loc.endswith("/") and loc != D + "/":
                blad("sitemap.xml", f"ukośnik na końcu {loc}")
            if not lm or daty.get(u) != lm:
                blad("sitemap.xml", f"lastmod {lm} dla {loc} niezgodny z seo-lastmod.json ({daty.get(u)})")

    # --- robots.txt ---
    p = os.path.join(ROOT, "robots.txt")
    if not os.path.exists(p) or not re.search(r"(?mi)^Sitemap:\s*https://", czytaj(p)):
        blad("robots.txt", "brak pliku albo linii Sitemap")

    print(f"Sprawdzone strony: {len(S)} (indeksowane: {len(indeksowane)})")
    if bledy:
        print(f"BŁĘDY ({len(bledy)}):")
        for b in bledy:
            print("  - " + b)
        sys.exit(1)
    print("OK: wszystkie sprawdzenia przeszły.")


if __name__ == "__main__":
    main()
