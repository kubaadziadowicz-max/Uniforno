# Favicon Uniforno

Wszystkie ikony serwisu powstają z jednego pliku: `favicon-zrodlo.svg`.

```bash
python3 narzedzia/favicon/generuj.py
```

Komenda (uruchamiana z katalogu głównego repo, wymaga tylko Pillow) nadpisuje w katalogu głównym:

| Plik | Rozmiar | Rysunek |
|---|---|---|
| `favicon.ico` | 16, 32, 48 | 16/32 – rysunki pikselowe, 48 – wzorzec |
| `favicon-16x16.png`, `favicon-32x32.png` | 16, 32 | rysunki pikselowe |
| `favicon.svg` | dowolny | responsywny: do 20 px rysunek 16, do 40 px rysunek 32, wyżej wzorzec |
| `apple-touch-icon.png` | 180 | wzorzec, pełne tło |
| `favicon-192x192.png`, `favicon-512x512.png`, `favicon.png` | 192, 512, 512 | wzorzec |
| `site.webmanifest` | – | nazwa, ikony 192 i 512, kolory strony |

## Zmiany

- **Kolory:** `fill` prostokąta `#tlo` (tło) i grupy `#kolor-znaku` (znak) w pliku źródłowym.
- **Zaokrąglenie:** `rx` prostokąta `#tlo` (112 przy 512, ok. 22% boku). Favicony (`favicon.svg`, `favicon.ico`,
  16/32 px) mają przezroczyste narożniki – Safari nie dokłada wtedy białej podkładki. `apple-touch-icon` i ikony
  192/512 zostają pełnym kwadratem bez przezroczystości (iOS i Android same zaokrąglają ikony).
- **Panel** (`uniforno-panel/public`) używa tych samych plików: `favicon.ico`, `favicon.svg`, 16/32 px i `apple-touch-icon`.
- **Kształt:** `#znak` to litera „U” z Cormorant Garamond Bold zamieniona na krzywe, pogrubiona obrysem
  (`stroke-width`), mieszcząca się w kole 70% szerokości. `#znak-32` i `#znak-16` to osobne rysunki
  na siatce 32 i 16 px – zmieniaj je w pełnych pikselach, żeby krawędzie zostały ostre.

Nazwy plików są stałe (Google woli stały adres), więc po zmianie wystarczy wygenerować i wdrożyć.
Tagi w `<head>` każdej strony (bez `rel="icon"` na 192/512 – Safari wziąłby do karty największą,
nieprzezroczystą ikonę i dodał białą podkładkę; 192/512 są tylko w `site.webmanifest`):

```html
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
```
