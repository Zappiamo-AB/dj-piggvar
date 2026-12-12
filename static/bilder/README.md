# Bilder i ögonblicksbilden

Webbversioner av riktiga foton från spelningar (designsystemet: inga stockfoton eller AI-bilder).
Flyttas till CMS:et i US4. Originalen checkas inte in. All metadata, även GPS-position, är borttagen.

## start-hero

- Källa: IMG_5198.HEIC (iPhone 14 Plus), en spelning sommaren 2026.
- Gästerna är suddade så att de inte går att känna igen. DJ:n syns bakifrån.
- Framtagen med:

```
sips -s format png IMG_5198.HEIC --out /tmp/IMG_5198.png
uv run --with "pillow>=11.3" python scripts/bildvarianter.py /tmp/IMG_5198.png static/bilder/start-hero \
  --format 16:9 --fokus 0.5,0.55 \
  --sudda 0.26,0.33,0.47,0.52 --sudda 0.48,0.315,0.535,0.50 \
  --sudda 0.52,0.31,0.665,0.45 --sudda 0.83,0.31,1.0,0.63
```
