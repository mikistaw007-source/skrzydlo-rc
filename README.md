# Skrzydło RC

Symulator samolotu RC w przeglądarce: pad Xbox (Bluetooth), gogle VR z telefonu z ruchem głowy, tryb 360, lot na tle własnej panoramy 360 i AR w pokoju (Android + ARCore).

Graj: https://mikistaw007-source.github.io/skrzydlo-rc/

- `index.html` to gotowa gra w jednym pliku (z wbudowanym three.js r128).
- `src/index.html` to źródło; `node build.js` po `npm i three@0.128.0` składa grę (wynik trafia do `dist/`).

## FPV Gdańsk

Dron FPV nad prawdziwym Gdańskiem (budynki, rzeki, drogi i teren z OpenStreetMap przez Overture Maps oraz wysokości terenu AWS Terrain Tiles). Pad Xbox, drążki dotykowe, gogle VR.

Graj: https://mikistaw007-source.github.io/skrzydlo-rc/gdansk/

- `gdansk/index.html` – symulator, `gdansk/gdansk.dat` – budynki i teren, `gdansk/teren.jpg` – mapa podłoża.
- `gdansk/narzedzia/` – skrypty, którymi przygotowano dane (`fetch.py`, potem `bake.py`).
- Dane mapy: © OpenStreetMap contributors (ODbL), Overture Maps Foundation.
