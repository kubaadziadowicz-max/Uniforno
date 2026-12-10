#!/usr/bin/env python3
"""Menu, menu mobilne, stopka i okruszki na wszystkich stronach (PL i EN) jednym skryptem.

Uruchomienie z katalogu repo:  python3 scripts/menu-stopka.py

Co robi na każdej stronie index.html (poza _preview/):
- podmienia <nav> (menu główne), menu mobilne i <footer> na wersję z tego pliku,
- dokleja wspólny CSS (<style id="uklad-css">) i, jeśli strona go nie ma, skrypt menu mobilnego,
- wstawia okruszki nad H1 (div.okruszki) i dane BreadcrumbList (script#okruszki-ld) na podstronach.

Skrypt jest idempotentny: można go puszczać wiele razy. Nowa strona = nowy wpis w NAZWY
(etykieta w okruszkach). Zmiana menu lub stopki = zmiana w MENU / STOPKA poniżej i jedno uruchomienie.
"""
import html
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMENA = "https://uniforno.pl"

# Etykiety stron w okruszkach (PL, EN). Klucz = adres bez prefiksu /en.
NAZWY = {
    "/produkty": ("Produkty", "Products"),
    "/produkty/koszulka": ("T-shirt", "T-shirt"),
    "/produkty/longsleeve": ("Longsleeve", "Long sleeve"),
    "/produkty/bluza-z-kapturem": ("Bluza z kapturem", "Hoodie"),
    "/produkty/crewneck": ("Crewneck", "Crewneck"),
    "/produkty/bluza-rozpinana": ("Bluza rozpinana", "Zip hoodie"),
    "/produkty/dresy": ("Spodnie dresowe", "Sweatpants"),
    "/produkty/krotkie-spodenki": ("Krótkie spodenki", "Shorts"),
    "/produkty/torby": ("Torby", "Bags"),
    "/oferta": ("Oferta", "Industries"),
    "/oferta/dla-firm": ("Dla całego zespołu", "For your whole team"),
    "/oferta/dla-gastronomii": ("Dla gastronomii i hoteli", "For hospitality & hotels"),
    "/oferta/dla-klubow-sportowych": ("Dla klubów sportowych", "For sports clubs"),
    "/oferta/dla-eventow": ("Dla eventów i konferencji", "For events & conferences"),
    "/oferta/dla-szkol": ("Dla szkół i uczelni", "For schools & universities"),
    "/oferta/dla-agencji": ("Dla agencji", "For agencies"),
    "/marki-odziezowe": ("Marki odzieżowe", "Clothing brands"),
    "/produkcja-merchu": ("Produkcja merchu", "Merch production"),
    "/bluzy-firmowe": ("Bluzy z logo", "Logo sweatshirts"),
    "/koszulki-firmowe-z-logo": ("Koszulki z logo firmy", "Company logo t-shirts"),
    "/koszulki-polo-dla-firm": ("Koszulki polo dla firm", "Company polo shirts"),
    "/koszulki-z-haftem-logo": ("Koszulki z haftem logo", "Embroidered logo t-shirts"),
    "/odziez-firmowa-wroclaw": ("Odzież firmowa Wrocław", "Company clothing in Wrocław"),
    "/projektowanie-logo-dla-firmy": ("Projektowanie logo", "Logo design"),
    "/realizacje": ("Realizacje", "Portfolio"),
    "/proces": ("Proces", "Process"),
    "/o-nas": ("O nas", "About"),
    "/kontakt": ("Kontakt", "Contact"),
    "/blog": ("Blog", "Blog"),
    "/blog/haft-vs-nadruk-co-wybrac": ("Haft czy nadruk", "Embroidery or print"),
    "/blog/ile-kosztuje-koszulka-firmowa-z-logo": ("Ile kosztuje koszulka z logo", "Logo t-shirt cost"),
    "/polityka-prywatnosci": ("Polityka prywatności", "Privacy Policy"),
}
# Strony bez okruszków (strona główna, podziękowanie, 404).
BEZ_OKRUSZKOW = {"/", "/dziekujemy", "/404"}

TXT = {
    "pl": {
        "o_nas": "O nas", "oferta": "Oferta", "produkty": "Produkty", "realizacje": "Realizacje",
        "proces": "Proces", "blog": "Blog", "kontakt": "Kontakt", "wycena": "Zapytaj o wycenę",
        "zamow": "Zamów online", "otworz": "Otwórz menu", "zamknij": "Zamknij menu",
        "firma": "Firma", "dla_kogo": "Dla kogo szyjemy", "co_szyjemy": "Co szyjemy",
        "odziez_z_logo": "Odzież z logo", "prawa": "© 2026 Uniforno. Wszystkie prawa zastrzeżone.",
        "polityka": "Polityka prywatności", "okruszki": "Okruszki", "start": "Uniforno",
    },
    "en": {
        "o_nas": "About", "oferta": "Industries", "produkty": "Products", "realizacje": "Portfolio",
        "proces": "Process", "blog": "Blog", "kontakt": "Contact", "wycena": "Get a quote",
        "zamow": "Order online", "otworz": "Open menu", "zamknij": "Close menu",
        "firma": "Company", "dla_kogo": "Who we make for", "co_szyjemy": "What we make",
        "odziez_z_logo": "Clothing with your logo", "prawa": "© 2026 Uniforno. All rights reserved.",
        "polityka": "Privacy Policy", "okruszki": "Breadcrumbs", "start": "Uniforno",
    },
}

OFERTA = [  # (adres, PL, EN)
    ("/marki-odziezowe", "Dla marek odzieżowych", "For clothing brands"),
    ("/produkcja-merchu", "Merch dla artystów i twórców", "Merch for artists & creators"),
    ("/oferta/dla-firm", "Dla całego zespołu", "For your whole team"),
    ("/oferta/dla-gastronomii", "Dla gastronomii i hoteli", "For hospitality & hotels"),
    ("/oferta/dla-klubow-sportowych", "Dla klubów sportowych", "For sports clubs"),
    ("/oferta/dla-eventow", "Dla eventów i konferencji", "For events & conferences"),
    ("/oferta/dla-szkol", "Dla szkół i uczelni", "For schools & universities"),
    ("/oferta/dla-agencji", "Dla agencji", "For agencies"),
]
PRODUKTY = [
    ("/produkty/koszulka", "T-shirt", "T-shirt"),
    ("/produkty/longsleeve", "Longsleeve", "Long sleeve"),
    ("/produkty/bluza-z-kapturem", "Bluza z kapturem", "Hoodie"),
    ("/produkty/crewneck", "Crewneck", "Crewneck"),
    ("/produkty/bluza-rozpinana", "Bluza rozpinana", "Zip hoodie"),
    ("/produkty/dresy", "Spodnie dresowe", "Sweatpants"),
]
WSZYSTKIE_PRODUKTY = ("/produkty", "Wszystkie produkty", "All products")
ODZIEZ_Z_LOGO = [
    ("/bluzy-firmowe", "Bluzy z logo", "Logo sweatshirts"),
    ("/koszulki-firmowe-z-logo", "Koszulki z logo firmy", "Company logo t-shirts"),
    ("/koszulki-polo-dla-firm", "Koszulki polo dla firm", "Company polo shirts"),
    ("/koszulki-z-haftem-logo", "Koszulki z haftem logo", "Embroidered logo t-shirts"),
    ("/odziez-firmowa-wroclaw", "Odzież firmowa Wrocław", "Company clothing in Wrocław"),
    ("/projektowanie-logo-dla-firmy", "Projektowanie logo", "Logo design"),
]

SVG_CHEV = '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>'
SVG_MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>'
SVG_X = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>'
SVG_TEL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>'
SVG_MAIL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>'
SVG_PIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>'

CSS = """<style id="uklad-css">
  /* Wspólne menu, menu mobilne, stopka, okruszki i bloki treści (scripts/menu-stopka.py) */
  .nav-links { display: flex; gap: 26px; list-style: none; margin: 0; padding: 0; }
  .nav-links > li { position: relative; }
  .nav-links a { font-size: 13px; font-weight: 400; letter-spacing: 0.04em; color: var(--muted); text-decoration: none; transition: color 0.2s; }
  .nav-links a:hover { color: var(--ink); }
  .has-dropdown > a { display: inline-flex; align-items: center; gap: 4px; }
  .chev { width: 12px; height: 12px; transition: transform 0.25s; }
  .has-dropdown:hover .chev, .has-dropdown:focus-within .chev { transform: rotate(180deg); }
  .dropdown { position: absolute; top: 100%; left: 50%; transform: translateX(-50%); padding-top: 18px; opacity: 0; visibility: hidden; transition: opacity 0.2s; }
  .has-dropdown:hover .dropdown, .has-dropdown:focus-within .dropdown { opacity: 1; visibility: visible; }
  .dropdown-inner { background: var(--paper); border: 0.5px solid var(--border); box-shadow: 0 20px 44px rgba(26,25,22,0.10); min-width: 250px; padding: 8px 0; }
  .dropdown-inner a { display: block; padding: 11px 22px; font-size: 13px; color: var(--muted); white-space: nowrap; transition: color 0.2s, background 0.2s; }
  .dropdown-inner a:hover { color: var(--ink); background: var(--warm); }
  .dropdown-inner a.dd-all { border-top: 0.5px solid var(--border); margin-top: 6px; padding-top: 13px; color: var(--ink); }
  .nav-toggle { display: none; background: none; border: none; cursor: pointer; color: var(--ink); padding: 4px; line-height: 0; }
  .nav-toggle svg { width: 26px; height: 26px; }
  .menu-overlay { position: fixed; inset: 0; background: rgba(26,25,22,0.4); z-index: 150; opacity: 0; pointer-events: none; transition: opacity 0.3s; }
  .menu-overlay.open { opacity: 1; pointer-events: auto; }
  .mobile-menu { position: fixed; top: 0; right: 0; bottom: 0; width: min(82vw, 340px); background: var(--paper); border-left: 0.5px solid var(--border); z-index: 200; transform: translateX(100%); visibility: hidden; transition: transform 0.32s ease, box-shadow 0.32s ease, visibility 0s linear 0.32s; padding: 88px 32px 40px; display: flex; flex-direction: column; overflow-y: auto; }
  .mobile-menu.open { transform: translateX(0); visibility: visible; box-shadow: -24px 0 60px rgba(26,25,22,0.10); transition: transform 0.32s ease, box-shadow 0.32s ease, visibility 0s; }
  .mobile-menu > a { font-family: var(--font-display); font-size: 20px; font-weight: 500; color: var(--ink); text-decoration: none; padding: 15px 0; border-bottom: 0.5px solid var(--border); transition: color 0.2s; }
  .mobile-menu > a:hover { color: var(--accent); }
  .mobile-sub { display: flex; flex-direction: column; padding: 6px 0 10px; border-bottom: 0.5px solid var(--border); }
  .mobile-sub a { font-family: var(--font-body); font-size: 14px; font-weight: 300; color: var(--muted); text-decoration: none; padding: 9px 0 9px 16px; transition: color 0.2s; }
  .mobile-sub a:hover { color: var(--accent); }
  .mobile-menu .mobile-cta { margin-top: 24px; background: var(--ink); color: var(--paper); font-family: var(--font-body); text-align: center; border: none; border-bottom: none; padding: 16px; font-size: 13px; letter-spacing: 0.06em; font-weight: 500; transition: background 0.2s, color 0.2s; }
  .mobile-menu .mobile-cta:hover { background: var(--accent); color: var(--ink); }
  .nav-close { position: absolute; top: 22px; right: 24px; background: none; border: none; cursor: pointer; color: var(--ink); line-height: 0; }
  .nav-close svg { width: 24px; height: 24px; }
  .site-footer { display: block; text-align: left; background: var(--ink); color: var(--paper); padding: 72px 48px 32px; border-top: 0.5px solid var(--border); }
  .footer-inner { max-width: 1200px; margin: 0 auto; }
  .footer-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 48px; flex-wrap: wrap; padding-bottom: 48px; border-bottom: 0.5px solid rgba(245,242,235,0.14); }
  .footer-logo-lg { font-family: var(--font-display); font-size: 28px; font-weight: 600; letter-spacing: 0.06em; margin-bottom: 22px; }
  .footer-logo-lg span { color: var(--accent); }
  .footer-contact { display: flex; flex-direction: column; gap: 10px; }
  .footer-contact a, .footer-contact .footer-address { display: inline-flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 300; color: rgba(245,242,235,0.7); text-decoration: none; transition: color 0.2s; }
  .footer-contact a:hover { color: var(--paper); }
  .footer-contact svg { width: 16px; height: 16px; color: var(--accent); flex-shrink: 0; }
  .footer-cta { font-size: 13px; font-weight: 500; letter-spacing: 0.06em; background: var(--accent); color: var(--ink); padding: 14px 28px; text-decoration: none; white-space: nowrap; transition: background 0.2s; }
  .footer-cta:hover { background: var(--paper); }
  .footer-cols { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 40px; padding: 48px 0; border-bottom: 0.5px solid rgba(245,242,235,0.14); }
  .footer-col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .footer-col-title { font-size: 11px; font-weight: 500; letter-spacing: 0.16em; color: var(--accent); text-transform: uppercase; margin-bottom: 4px; }
  .footer-col a { font-size: 14px; font-weight: 300; color: rgba(245,242,235,0.7); text-decoration: none; transition: color 0.2s; }
  .footer-col a:hover { color: var(--paper); }
  .footer-bottom { display: flex; align-items: center; justify-content: space-between; padding-top: 28px; gap: 16px; flex-wrap: wrap; }
  .footer-bottom .footer-copy, .footer-bottom a { font-size: 12px; font-weight: 300; color: rgba(245,242,235,0.5); text-decoration: none; transition: color 0.2s; }
  .footer-bottom a:hover { color: var(--paper); }
  .okruszki { font-family: var(--font-body); font-size: 12.5px; font-weight: 400; letter-spacing: 0.02em; line-height: 1.5; margin: 0 0 16px; }
  .okruszki ol { list-style: none; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin: 0; padding: 0; }
  .okruszki li { display: inline-flex; align-items: center; gap: 8px; color: #5f5b55; }
  .okruszki li + li::before { content: '/'; color: var(--accent); }
  .okruszki a { color: var(--ink); text-decoration: none; border-bottom: 0.5px solid rgba(26,25,22,0.25); transition: color 0.2s, border-color 0.2s; }
  .okruszki a:hover { color: var(--accent); border-color: var(--accent); }
  .zobacz-tez { max-width: 860px; margin: 0 auto; padding: 8px 48px 56px; }
  .zobacz-tez h2 { font-family: var(--font-display); font-size: clamp(26px, 3vw, 36px); font-weight: 500; line-height: 1.2; color: var(--ink); margin-bottom: 16px; }
  .zobacz-tez ul { list-style: none; padding: 0; margin: 20px 0 0; display: flex; flex-direction: column; gap: 10px; }
  .zobacz-tez li a { font-size: 15px; font-weight: 400; color: var(--ink); text-decoration: none; display: flex; align-items: center; gap: 8px; border-bottom: 0.5px solid var(--border); padding-bottom: 10px; width: 100%; transition: color 0.2s; }
  .zobacz-tez li a::before { content: '\\2192'; color: var(--accent); font-size: 14px; flex-shrink: 0; }
  .zobacz-tez li a:hover { color: var(--accent); }
  .prose + .zobacz-tez { max-width: 760px; padding-top: 48px; }
  picture.img-wrap { display: contents; }
  /* Bloki treści stron produktów, ofert i stron pod frazy */
  .tabela { width: 100%; border-collapse: collapse; margin: 20px 0 10px; font-size: 14px; line-height: 1.5; }
  .tabela th { text-align: left; font-size: 11px; font-weight: 500; letter-spacing: 0.12em; text-transform: uppercase; color: var(--ink); padding: 12px 14px; background: var(--warm); border-bottom: 1px solid var(--accent); }
  .tabela td { padding: 12px 14px; border-bottom: 0.5px solid var(--border); color: var(--ink); font-weight: 300; vertical-align: top; }
  .tabela td:first-child { font-weight: 500; }
  .lista { list-style: none; margin: 16px 0 14px; padding: 0; display: flex; flex-direction: column; gap: 12px; }
  .lista li { position: relative; padding-left: 24px; font-size: 15px; font-weight: 300; line-height: 1.7; color: var(--ink); }
  .lista li::before { content: ''; position: absolute; left: 0; top: 10px; width: 7px; height: 7px; background: var(--accent); border-radius: 50%; }
  .lista li strong { font-weight: 500; }
  .kroki { list-style: none; counter-reset: krok; margin: 20px 0 14px; padding: 0; display: grid; gap: 12px; }
  .kroki li { counter-increment: krok; position: relative; padding: 18px 20px 18px 66px; border: 0.5px solid var(--border); background: #fbf9f4; font-size: 15px; font-weight: 300; line-height: 1.65; color: var(--ink); }
  .kroki li::before { content: counter(krok, decimal-leading-zero); position: absolute; left: 20px; top: 15px; font-family: var(--font-display); font-size: 24px; color: var(--accent); }
  .kroki li strong { display: block; font-weight: 500; margin-bottom: 2px; }
  .faq { margin-top: 22px; }
  .faq details { border: 0.5px solid var(--border); background: var(--paper); }
  .faq details + details { border-top: none; }
  .faq summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 18px; padding: 20px 24px; font-family: var(--font-display); font-size: 21px; font-weight: 500; line-height: 1.25; color: var(--ink); }
  .faq summary::-webkit-details-marker { display: none; }
  .faq summary::after { content: ''; width: 9px; height: 9px; flex-shrink: 0; margin-top: -5px; border-right: 1.5px solid var(--accent); border-bottom: 1.5px solid var(--accent); transform: rotate(45deg); transition: transform 0.25s; }
  .faq details[open] summary::after { transform: rotate(-135deg); margin-top: 5px; }
  .faq details p { padding: 0 24px 22px; margin: 0; font-size: 15px; font-weight: 300; line-height: 1.8; color: var(--ink); }
  .figura { margin: 26px 0 10px; }
  .figura img { display: block; width: 100%; height: auto; border: 0.5px solid var(--border); background: #f1ece1; }
  .figura figcaption { font-size: 13px; font-weight: 300; line-height: 1.55; color: #5f5b55; margin-top: 10px; }
  .figura-waska { max-width: 300px; }
  .figury { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin: 26px 0 10px; }
  .figury .figura { margin: 0; }
  .content-block p a, .prose p a, .lista a, .kroki a, .faq a, .tabela a, .zobacz-tez p a, .figura figcaption a, .prod-hero-desc a, .brand-hero-desc a, .sub-intro a, .hero-desc a { color: var(--ink); text-decoration: underline; text-decoration-color: var(--accent); text-underline-offset: 3px; }
  .content-block p a:hover, .prose p a:hover, .lista a:hover, .kroki a:hover, .faq a:hover, .prod-hero-desc a:hover, .brand-hero-desc a:hover, .sub-intro a:hover, .hero-desc a:hover { color: var(--accent); }
  .prod-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 22px; margin: 22px 0 10px; }
  .prod-card { display: flex; flex-direction: column; text-decoration: none; border: 0.5px solid var(--border); background: var(--paper); overflow: hidden; transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease; }
  .prod-card:hover { transform: translateY(-4px); box-shadow: 0 18px 40px rgba(26,25,22,0.10); border-color: var(--accent); }
  .prod-card-img { aspect-ratio: 1 / 1; background: #f1ece1; overflow: hidden; }
  .prod-card-img img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.4s ease; }
  .prod-card:hover .prod-card-img img { transform: scale(1.04); }
  .prod-card-body { padding: 18px 20px 22px; display: flex; flex-direction: column; gap: 6px; }
  .prod-card-name { font-family: var(--font-display); font-size: 22px; font-weight: 500; color: var(--ink); line-height: 1.15; }
  .prod-card-desc { font-size: 13.5px; font-weight: 300; line-height: 1.6; color: #5f5b55; }
  .przyciski { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; margin-top: 22px; }
  .przyciski-srodek { justify-content: center; margin-top: 28px; }
  .o-uniforno { background: var(--warm); padding: 32px 34px !important; border-bottom: none !important; }
  .o-uniforno h2 { margin-bottom: 12px; }
  .o-uniforno p a { color: var(--ink); text-decoration: underline; text-decoration-color: var(--accent); text-underline-offset: 3px; }
  .wpis-daty { font-size: 13px !important; color: #5f5b55 !important; margin-top: 14px; margin-bottom: 0 !important; }
  @media (max-width: 540px) { .o-uniforno { padding: 26px 22px !important; } }
  @media (max-width: 900px) { .prod-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; } }
  @media (max-width: 540px) {
    .tabela { font-size: 13px; } .tabela th, .tabela td { padding: 10px 8px; }
    .faq summary { font-size: 19px; padding: 18px 18px; } .faq details p { padding: 0 18px 20px; }
    .kroki li { padding: 16px 16px 16px 56px; } .kroki li::before { left: 16px; }
    .figury { grid-template-columns: minmax(0, 1fr); }
    .prod-grid { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 980px) {
    nav { padding: 16px 24px; }
    .nav-links { display: none; }
    .nav-cta { display: none; }
    .nav-toggle { display: inline-flex; }
    .site-footer { padding: 56px 24px 28px; }
    .footer-cols { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 36px 28px; }
  }
  @media (max-width: 900px) { .zobacz-tez { padding: 4px 24px 44px; } }
  @media (max-width: 620px) {
    .footer-cols { gap: 30px 20px; padding: 36px 0; }
    .footer-col a { font-size: 13.5px; }
    .footer-top { flex-direction: column; gap: 28px; padding-bottom: 36px; }
    .footer-bottom { flex-direction: column; align-items: flex-start; gap: 8px; }
  }
  @media (max-width: 340px) { .footer-cols { grid-template-columns: minmax(0, 1fr); } }
</style>"""

NAV_CSS = """<style id="uklad-nav-css">
  /* Przyciski menu na prostych stronach (podziękowanie, polityka prywatności, 404), jak na pozostałych stronach */
  nav { justify-content: space-between; gap: 20px; }
  .nav-cta { font-size: 13px; font-weight: 500; letter-spacing: 0.06em; background: var(--ink); color: var(--paper); padding: 10px 24px; border: none; cursor: pointer; text-decoration: none; transition: background 0.2s, color 0.2s; }
  .nav-cta:hover { background: var(--accent); color: var(--ink); }
  .nav-actions { display: flex; align-items: center; gap: 10px; }
  .nav-actions .nav-cta { background: transparent; color: var(--ink); box-shadow: inset 0 0 0 1px rgba(26,25,22,.4); }
  .nav-actions .nav-cta:hover { background: var(--ink); color: var(--paper); box-shadow: inset 0 0 0 1px var(--ink); }
  .nav-order { font-family: var(--font-body); font-size: 13px; font-weight: 500; letter-spacing: .06em; background: var(--ink); color: var(--paper); padding: 10px 22px; text-decoration: none; white-space: nowrap; transition: background .2s, color .2s; }
  .nav-order:hover { background: var(--accent); color: var(--ink); }
  @media (max-width: 1240px) { nav:has(.nav-links) .nav-actions .nav-cta { display: none; } }
  @media (min-width: 901px) and (max-width: 1060px) { .nav-links { gap: 18px; } }
  @media (max-width: 900px) {
    nav .lang-switch { margin-left: auto; }
    .nav-actions { margin-left: 12px; }
    .nav-order { font-size: 12px; padding: 9px 14px; }
    .nav-toggle { margin-left: 8px; }
  }
  @media (max-width: 640px) { .nav-actions .nav-cta { display: none; } }
  @media (max-width: 420px) {
    nav { padding-left: 16px; padding-right: 16px; gap: 0; }
    .nav-actions { margin-left: 10px; }
    .nav-order { font-size: 11.5px; letter-spacing: .04em; padding: 8px 11px; }
    .nav-toggle { margin-left: 4px; }
  }
  @media (max-width: 360px) { .logo { font-size: 19px; } .lang-switch { gap: 4px; } .nav-order { padding: 8px 9px; } }
</style>"""

JS = """<script id="uklad-js">
  (function() {
    var toggle = document.getElementById('nav-toggle');
    var menu = document.getElementById('mobile-menu');
    var overlay = document.getElementById('menu-overlay');
    var closeBtn = document.getElementById('nav-close');
    if (!toggle || !menu || !overlay) return;
    var open = function() { menu.classList.add('open'); overlay.classList.add('open'); toggle.setAttribute('aria-expanded', 'true'); document.body.style.overflow = 'hidden'; };
    var close = function() { menu.classList.remove('open'); overlay.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); document.body.style.overflow = ''; };
    toggle.addEventListener('click', open);
    if (closeBtn) closeBtn.addEventListener('click', close);
    overlay.addEventListener('click', close);
    menu.querySelectorAll('a').forEach(function(a) { a.addEventListener('click', close); });
  })();
</script>"""


def e(s):
    return html.escape(s, quote=True)


def adres_pliku(rel):
    """Ścieżka pliku -> adres URL (bez domeny)."""
    if rel == "404.html":
        return "/404"
    sciezka = "/" + rel[: -len("index.html")].rstrip("/")
    return sciezka if sciezka != "" else "/"


def jezyk(url):
    return "en" if url == "/en" or url.startswith("/en/") else "pl"


def baza(url):
    """Adres bez prefiksu /en."""
    if url == "/en":
        return "/"
    return url[3:] if url.startswith("/en/") else url


def z_jezykiem(url_bazowy, lang):
    if lang == "pl":
        return url_bazowy
    return "/en" if url_bazowy == "/" else "/en" + url_bazowy


def istnieje(url):
    if url == "/":
        return os.path.exists(os.path.join(ROOT, "index.html"))
    return os.path.exists(os.path.join(ROOT, url.lstrip("/"), "index.html"))


def nav(lang, url):
    t = TXT[lang]
    L = lambda u: z_jezykiem(u, lang)
    i = 1 if lang == "pl" else 2
    oferta = "\n".join(f'        <a href="{L(a)}">{e(x[i])}</a>' for x in OFERTA for a in [x[0]])
    produkty = "\n".join(f'        <a href="{L(x[0])}">{e(x[i])}</a>' for x in PRODUKTY)
    produkty += f'\n        <a class="dd-all" href="{L(WSZYSTKIE_PRODUKTY[0])}">{e(WSZYSTKIE_PRODUKTY[i])}</a>'
    # przełącznik języka: odpowiednik strony w drugim języku, a jeśli go nie ma, strona główna
    drugi = "en" if lang == "pl" else "pl"
    alt = z_jezykiem(baza(url), drugi)
    if url == "/404" or not istnieje(alt):
        alt = z_jezykiem("/", drugi)
    if lang == "pl":
        przel = f'<div class="lang-switch"><span class="lang-cur">PL</span><span class="lang-sep">/</span><a href="{alt}">EN</a></div>'
    else:
        przel = f'<div class="lang-switch"><a href="{alt}">PL</a><span class="lang-sep">/</span><span class="lang-cur">EN</span></div>'
    zamow = "/zamow" if lang == "pl" else "/zamow/en"
    return f"""<nav>
  <a class="logo" href="{L('/')}">Uniforn<span>o</span></a>
  <ul class="nav-links">
    <li><a href="{L('/o-nas')}">{t['o_nas']}</a></li>
    <li class="has-dropdown">
      <a href="{L('/oferta')}">{t['oferta']} {SVG_CHEV}</a>
      <div class="dropdown"><div class="dropdown-inner">
{oferta}
      </div></div>
    </li>
    <li class="has-dropdown">
      <a href="{L('/produkty')}">{t['produkty']} {SVG_CHEV}</a>
      <div class="dropdown"><div class="dropdown-inner">
{produkty}
      </div></div>
    </li>
    <li><a href="{L('/realizacje')}">{t['realizacje']}</a></li>
    <li><a href="{L('/proces')}">{t['proces']}</a></li>
    <li><a href="{L('/blog')}">{t['blog']}</a></li>
    <li><a href="{L('/kontakt')}">{t['kontakt']}</a></li>
  </ul>
  {przel}
  <div class="nav-actions"><a class="nav-cta" href="{L('/kontakt')}">{t['wycena']}</a><a class="nav-order" href="{zamow}">{t['zamow']}</a></div>
  <button class="nav-toggle" id="nav-toggle" aria-label="{t['otworz']}" aria-expanded="false">
    {SVG_MENU}
  </button>
</nav>"""


def menu_mobilne(lang):
    t = TXT[lang]
    L = lambda u: z_jezykiem(u, lang)
    i = 1 if lang == "pl" else 2
    oferta = "\n".join(f'    <a href="{L(x[0])}">{e(x[i])}</a>' for x in OFERTA)
    produkty = "\n".join(f'    <a href="{L(x[0])}">{e(x[i])}</a>' for x in PRODUKTY + [WSZYSTKIE_PRODUKTY])
    return f"""<div class="menu-overlay" id="menu-overlay"></div>
<div class="mobile-menu" id="mobile-menu">
  <button class="nav-close" id="nav-close" aria-label="{t['zamknij']}">
    {SVG_X}
  </button>
  <a href="{L('/o-nas')}">{t['o_nas']}</a>
  <a href="{L('/oferta')}">{t['oferta']}</a>
  <div class="mobile-sub">
{oferta}
  </div>
  <a href="{L('/produkty')}">{t['produkty']}</a>
  <div class="mobile-sub">
{produkty}
  </div>
  <a href="{L('/realizacje')}">{t['realizacje']}</a>
  <a href="{L('/proces')}">{t['proces']}</a>
  <a href="{L('/blog')}">{t['blog']}</a>
  <a href="{L('/kontakt')}">{t['kontakt']}</a>
  <a class="mobile-cta" href="{L('/kontakt')}">{t['wycena']}</a>
</div>"""


def stopka(lang):
    t = TXT[lang]
    L = lambda u: z_jezykiem(u, lang)
    i = 1 if lang == "pl" else 2
    kol = lambda lista: "\n".join(f'        <a href="{L(x[0])}">{e(x[i])}</a>' for x in lista)
    firma = [("/o-nas", t["o_nas"], t["o_nas"]), ("/oferta", t["oferta"], t["oferta"]),
             ("/produkty", t["produkty"], t["produkty"]), ("/realizacje", t["realizacje"], t["realizacje"]),
             ("/proces", t["proces"], t["proces"]), ("/blog", t["blog"], t["blog"]),
             ("/kontakt", t["kontakt"], t["kontakt"])]
    return f"""<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-top">
      <div class="footer-brand">
        <div class="footer-logo-lg">Uniforn<span>o</span></div>
        <div class="footer-contact">
          <a href="tel:+48780159705">
            {SVG_TEL}
            +48 780 159 705
          </a>
          <a href="mailto:kontakt@uniforno.pl">
            {SVG_MAIL}
            kontakt@uniforno.pl
          </a>
          <div class="footer-address">
            {SVG_PIN}
            ul. Jesionowa 3, 55-011 Siechnice
          </div>
        </div>
      </div>
      <a class="footer-cta" href="{L('/kontakt')}">{t['wycena']}</a>
    </div>
    <div class="footer-cols">
      <div class="footer-col">
        <div class="footer-col-title">{t['firma']}</div>
{kol(firma)}
      </div>
      <div class="footer-col">
        <div class="footer-col-title">{t['dla_kogo']}</div>
{kol(OFERTA)}
      </div>
      <div class="footer-col">
        <div class="footer-col-title">{t['co_szyjemy']}</div>
{kol(PRODUKTY)}
      </div>
      <div class="footer-col">
        <div class="footer-col-title">{t['odziez_z_logo']}</div>
{kol(ODZIEZ_Z_LOGO)}
      </div>
    </div>
    <div class="footer-bottom">
      <div class="footer-copy">{t['prawa']}</div>
      <a href="{L('/polityka-prywatnosci')}">{t['polityka']}</a>
    </div>
  </div>
</footer>"""


def okruszki_lista(url):
    """[(nazwa, adres)] od strony głównej do bieżącej."""
    lang = jezyk(url)
    b = baza(url)
    if b in BEZ_OKRUSZKOW or url == "/404":
        return None
    i = 0 if lang == "pl" else 1
    czesci = b.strip("/").split("/")
    lista = [(TXT[lang]["start"], z_jezykiem("/", lang))]
    for n in range(1, len(czesci) + 1):
        b_n = "/" + "/".join(czesci[:n])
        if b_n not in NAZWY:
            sys.exit(f"Brak etykiety okruszków dla {b_n} (dopisz do NAZWY w scripts/menu-stopka.py)")
        lista.append((NAZWY[b_n][i], z_jezykiem(b_n, lang)))
    return lista


def okruszki_html(url, lista):
    lang = jezyk(url)
    poz = []
    for n, (nazwa, adres) in enumerate(lista):
        if n == len(lista) - 1:
            poz.append(f'<li aria-current="page">{e(nazwa)}</li>')
        else:
            poz.append(f'<li><a href="{adres}">{e(nazwa)}</a></li>')
    return f'<div class="okruszki" role="navigation" aria-label="{TXT[lang]["okruszki"]}"><ol>{"".join(poz)}</ol></div>'


def okruszki_ld(lista):
    dane = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": n + 1, "name": nazwa,
             "item": DOMENA + ("/" if adres == "/" else adres)}
            for n, (nazwa, adres) in enumerate(lista)
        ],
    }
    return '<script type="application/ld+json" id="okruszki-ld">\n' + json.dumps(dane, ensure_ascii=False, indent=2) + "\n</script>"


def wstaw_przed_head(t, blok, ident):
    t = re.sub(r'\n?<(style|script)[^>]*id="' + ident + r'"[^>]*>[\s\S]*?</\1>', "", t)
    return t.replace("</head>", blok + "\n</head>", 1)


def przetworz(rel):
    p = os.path.join(ROOT, rel)
    t = open(p, encoding="utf-8").read()
    o = t
    url = adres_pliku(rel)
    lang = jezyk(url)

    # menu główne: pierwszy <nav> w <body>
    i_body = t.find("<body")
    m = re.compile(r"<nav>[\s\S]*?</nav>").search(t, i_body)
    if not m:
        sys.exit(f"{rel}: brak <nav>")
    t = t[: m.start()] + nav(lang, url) + t[m.end():]

    # menu mobilne: usuń istniejące, wstaw za </nav>
    t = re.sub(r'\n?<div class="menu-overlay" id="menu-overlay"></div>', "", t)
    t = re.sub(r'\n?<div class="mobile-menu" id="mobile-menu">[\s\S]*?\n</div>', "", t)
    i_nav = t.find("</nav>", t.find("<body")) + len("</nav>")
    t = t[:i_nav] + "\n" + menu_mobilne(lang) + t[i_nav:]

    # stopka
    m = re.search(r"<footer[^>]*>[\s\S]*?</footer>", t)
    if not m:
        sys.exit(f"{rel}: brak <footer>")
    t = t[: m.start()] + stopka(lang) + t[m.end():]

    # stary CSS prostej stopki (strony z jasną stopką): usuń reguły, które gryzą się z .site-footer
    t = re.sub(r"\n\s*footer \{ padding: 32px 48px;[^\n]*\}", "", t)
    t = re.sub(r"\n\s*\.footer-logo \{[^\n]*\}|\n\s*\.footer-logo span \{[^\n]*\}|\n\s*\.footer-links \{[^\n]*\}|\n\s*\.footer-links a(:hover)? \{[^\n]*\}", "", t)
    t = re.sub(r"\s*footer \{ flex-direction: column; gap: 16px; padding: 24px; text-align: center; \}", "", t)

    # wspólny CSS i skrypt menu mobilnego
    t = wstaw_przed_head(t, CSS, "uklad-css")
    wlasny_css = re.sub(r'<style[^>]*id="uklad(?:-nav)?-css"[^>]*>[\s\S]*?</style>', "", t)
    if ".nav-actions" not in "".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", wlasny_css)):
        t = wstaw_przed_head(t, NAV_CSS, "uklad-nav-css")
    t = re.sub(r'\n?<script id="uklad-js">[\s\S]*?</script>', "", t)
    if "getElementById('nav-toggle')" not in t:
        t = t.replace("</body>", JS + "\n</body>", 1)

    # okruszki nad H1 i BreadcrumbList
    t = re.sub(r'<div class="okruszki"[^>]*>[\s\S]*?</div>\s*', "", t)
    t = re.sub(r'\n?<script type="application/ld\+json" id="okruszki-ld">[\s\S]*?</script>', "", t)
    lista = okruszki_lista(url)
    if lista:
        m = re.search(r"<h1[\s>]", t)
        if not m:
            sys.exit(f"{rel}: brak H1")
        poczatek = m.start()
        # jeśli tuż nad H1 jest nadtytuł (eyebrow), okruszki idą nad niego
        przed = t[max(0, poczatek - 400): poczatek]
        me = None
        for me in re.finditer(r'<div class="(?:eyebrow|page-eyebrow)[^"]*">[^<]*</div>\s*$', przed):
            pass
        if me:
            poczatek = poczatek - len(przed) + me.start()
        wciecie = re.search(r"[ \t]*$", t[:poczatek]).group(0)
        t = t[:poczatek] + okruszki_html(url, lista) + "\n" + wciecie + t[poczatek:]
        t = wstaw_przed_head(t, okruszki_ld(lista), "okruszki-ld")

    if t != o:
        open(p, "w", encoding="utf-8").write(t)
        return True
    return False


def pliki():
    wynik = []
    for kat, _, nazwy in os.walk(ROOT):
        rel_kat = os.path.relpath(kat, ROOT)
        if rel_kat.startswith(("_preview", ".git", "node_modules", "scripts", "narzedzia", ".claude")):
            continue
        for n in nazwy:
            if n == "index.html" or (rel_kat == "." and n == "404.html"):
                wynik.append(os.path.normpath(os.path.join(rel_kat, n)))
    return sorted(wynik)


if __name__ == "__main__":
    for r in pliki():  # najpierw sprawdź etykiety wszystkich stron, dopiero potem zapisuj
        okruszki_lista(adres_pliku(r))
    zmienione = [r for r in pliki() if przetworz(r)]
    print(f"Zmienione pliki: {len(zmienione)}")
