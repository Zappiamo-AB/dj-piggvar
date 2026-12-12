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
