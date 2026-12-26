# Bilder i ögonblicksbilden

Webbversioner av riktiga foton från spelningar. Flyttas till CMS:et i US4. Originalen checkas
inte in. All metadata, även GPS-position, är borttagen.

Bara klassisk bildbehandling används: beskärning, färg och oskärpa. Ingen generativ AI som
lägger till, tar bort eller ritar om innehåll (designsystemets regel om foton).

## start-hero

- Källa: IMG_5198.HEIC (iPhone 14 Plus), en spelning sommaren 2026.
- Kort skärpedjup: DJ:n och mixerbordet är skarpa, bakgrunden blir gradvis suddigare och
  ljusslingorna blir bokeh. Gästerna går inte att känna igen. Inställningarna finns i
  `start-hero.toml`.
- Framtagen med:

```
sips -s format png IMG_5198.HEIC --out /tmp/IMG_5198.png
uv run --with "pillow>=11.3" --with numpy python scripts/skarpedjup.py \
  /tmp/IMG_5198.png /tmp/start-hero.png static/bilder/start-hero.toml
uv run --with "pillow>=11.3" python scripts/bildvarianter.py /tmp/start-hero.png \
  static/bilder/start-hero --format 16:9
```

## dj-stig

- Källa: `arkiv/img-1477.jpg` (1104×736), en hand på jogghjulet. Fotograf: Stig. Ägarens beslut
  2026-12-26: "Använd [bilden static/bilder/arkiv/img-1477.jpg]."
- DJ Stigs foto på DJ-sidan och i DJ-listan på Om oss. Beskuren till 4:3 i mitten, som ramen i
  designsystemets DJProfile och DJCard. Inget suddas, eftersom inga ansikten eller gäster syns.
- Originalet är för litet för fler bredder utan uppskalning: utsnittet i 4:3 är 981 px brett,
  så bara 640 px finns.
- Framtagen med:

```
uv run --with "pillow>=11.3" python scripts/bildvarianter.py static/bilder/arkiv/img-1477.jpg \
  static/bilder/dj-stig --format 4:3
```

## arkiv

Elva foton av DJ-utrustningen, tagna av Stig för hans UF-företag. Ägarens beslut: "Fotografen
är Stig, han tog bilderna till sitt UF-företag." Bygget använder dem inte direkt. Alla visar
utrustning i mörker. På fyra av dem syns en hand, men inga ansikten och inga gäster.
`img-1477.jpg` används som DJ Stigs foto (`dj-stig` ovan).

En JPEG per foto, längsta sidan högst 2 400 px utan uppskalning, ingen beskärning eller annan
bearbetning. Filnamnet följer originalets (`IMG_5789.JPEG` blir `img-5789.jpg`).

| Fil | Källa | Motiv |
|-----|-------|-------|
| `img-1476.jpg` | IMG_1476.JPEG, 1104×736 | Mixerbordets vridrattar i närbild från sidan, jogghjulets metallkant i förgrunden. Inga lampor tända, mörkt och grått |
| `img-1477.jpg` | IMG_1477.JPEG, 1104×736 | En hand på jogghjulet, vars mitt lyser som en vit ring. Röda knappar, blå pads och en nivåmätare. Starkare blått än `img-5846.jpg` |
| `img-1478.jpg` | IMG_1478.JPEG, 1104×736 | Jogghjulet rakt ovanifrån med lysande mitt och tempofadern till höger. Gråskaligt |
| `img-1492.jpg` | IMG_1492.JPEG, 1104×736 | Mixerdelen snett från sidan: färgade nivåmätare, orange CUE-knapp och blå decknappar. Ljusare än `img-5808.jpg` |
| `img-1493.jpg` | IMG_1493.JPEG, 1104×736 | Jogghjulet från sidan med svagt blått sken, mycket mörkt |
| `img-5789.jpg` | IMG_5789.JPEG, 5184×3456, Canon EOS 550D, 2021 | Vridrattar på ett mixerbord, kort skärpedjup, nästan svart |
| `img-5808.jpg` | IMG_5808.JPEG, 5184×3456, Canon EOS 550D, 2021 | Mixerdelen snett från sidan med orange, röda och blå knappar som lyser, kort skärpedjup |
| `img-5817.jpg` | IMG_5817.JPEG, 5184×3456, Canon EOS 550D, 2021 | Jogghjulet ovanifrån med röda knappar runt om, LOAD-knappar och nivåmätare till höger |
| `img-5830.jpg` | IMG_5830.JPEG, 5184×3456, Canon EOS 550D, 2021 | En hand på kanalfadrarna i rött ljus, nivåmätare och MASTER CUE |
| `img-5837.jpg` | IMG_5837.JPEG, 5184×3456, Canon EOS 550D, 2021 | En hand på jogghjulet, röda knappar ovanför och blå pads nedanför |
| `img-5846.jpg` | IMG_5846.JPEG, 5184×3456, Canon EOS 550D, 2021 | Ett finger på jogghjulet, vars mitt lyser som en vit ring, röda knappar runt om |

De fem i 1104×736 saknar kamerauppgifter. `img-1477.jpg` och `img-1492.jpg` ser ut som
bearbetade versioner av `img-5846.jpg` och `img-5808.jpg`, och `img-1476.jpg`, `img-1478.jpg`
och `img-1493.jpg` är troligen också från samma tillfälle.

Förslag på användning:

- DJ-sidans platshållare (T112), när en DJ saknar porträtt: de färgstarka närbilderna
  `img-5808.jpg`, `img-5817.jpg` och `img-5846.jpg`, som inte visar någon person.
- Foton i Sanity (T111 och T118): alla elva kan laddas upp som bildbank för utrustning,
  Om oss och Utrustning. Bilderna med en hand (`img-1477.jpg`, `img-5830.jpg`,
  `img-5837.jpg`, `img-5846.jpg`) visar att någon spelar.
- De mörka bilderna (`img-1493.jpg`, `img-5789.jpg`) passar som bakgrund med text ovanpå.
- Fotografen anges som Stig där bilderna används.

Framtagna med ett kort skript utanför repot, motsvarande:

```
uv run --with "pillow>=11.3" python -c '
from pathlib import Path
from PIL import Image, ImageOps
for f in sorted(Path("DJ Piggvar bilder").glob("*.JPEG")):
    with Image.open(f) as o:
        b = ImageOps.exif_transpose(o).convert("RGB")
    b.thumbnail((2400, 2400), Image.Resampling.LANCZOS)  # skalar aldrig upp
    ut = Path("static/bilder/arkiv") / (f.stem.lower().replace("_", "-") + ".jpg")
    b.save(ut, quality=80, optimize=True, progressive=True)  # ingen exif eller ICC-profil
'
```
