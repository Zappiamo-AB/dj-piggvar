"""Kort skärpedjup med linsoskärpa: skarpt motiv, mjukt allt suddigare bakgrund och bokeh.

Klassisk bildbehandling, ingen generativ AI: varje pixel kommer från originalfotot (se
static/bilder/README.md). Gör också gäster i bakgrunden oigenkännliga.

Användning (Pillow och numpy behövs bara här, inte i projektet):
    uv run --with "pillow>=11.3" --with numpy python scripts/skarpedjup.py \
        original.png ut.png static/bilder/start-hero.toml
"""

import argparse
import tomllib
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

GAMMA = 2.2


def beskar(kalla: Path, installning: dict[str, Any]) -> Image.Image:
    bredd_del, hojd_del = (int(v) for v in installning["format"].split(":"))
    with Image.open(kalla) as original:
        bild = ImageOps.exif_transpose(original).convert("RGB")
    bredd, hojd = bild.size
    ny_hojd = round(bredd * hojd_del / bredd_del)
    topp = round((hojd - ny_hojd) * installning["fokus_y"])
    bild = bild.crop((0, topp, bredd, topp + ny_hojd))
    mal = installning["bredd"]
    return bild.resize((mal, round(mal * hojd_del / bredd_del)), Image.Resampling.LANCZOS)


def linsoskarpa(bild: np.ndarray, radie: int, hogdager: float) -> np.ndarray:
    """Skivformad oskärpa i linjärt ljus. Bara vita ljuspunkter förstärks till bokeh-skivor."""
    hojd, bredd, _ = bild.shape
    linjar = bild**GAMMA
    vit = linjar.min(axis=-1, keepdims=True)
    linjar = linjar * (1 + hogdager * vit**2)
    yy, xx = np.mgrid[-radie : radie + 1, -radie : radie + 1]
    skiva = (xx**2 + yy**2 <= radie**2).astype(float)
    skiva /= skiva.sum()
    karna = np.zeros((hojd, bredd))
    karna[: skiva.shape[0], : skiva.shape[1]] = skiva
    karna = np.roll(karna, (-radie, -radie), (0, 1))
    frekvens = np.fft.rfft2(karna)
    ut = np.stack(
        [np.fft.irfft2(np.fft.rfft2(linjar[..., k]) * frekvens, s=(hojd, bredd)) for k in range(3)],
        axis=-1,
    )
    ut = np.clip(ut, 0, None)
    ut = ut / (1 + hogdager * ut.min(axis=-1, keepdims=True) ** 2)
    ut = ut / np.maximum(1, ut.max(axis=-1, keepdims=True))  # behåll färgtonen
    return np.asarray(ut ** (1 / GAMMA))


def djupkarta(bild: Image.Image, installning: dict[str, Any]) -> np.ndarray:
    """0 = i fokus, 1 = längst bort. Golvet blir suddigare uppåt, motivet är alltid skarpt."""
    bredd, hojd = bild.size
    y = np.linspace(0, 1, hojd)[:, None] * np.ones((1, bredd))
    skarpt, suddigt = installning["golv_skarpt"], installning["golv_suddigt"]
    x = np.clip((skarpt - y) / (skarpt - suddigt), 0, 1)
    djup = x * x * (3 - 2 * x)
    mask = Image.new("L", bild.size, 0)
    ImageDraw.Draw(mask).polygon([(px * bredd, py * hojd) for px, py in installning["motiv"]], 255)
    kant = installning["kant"] * bredd / 1000
    motiv = np.asarray(mask.filter(ImageFilter.GaussianBlur(kant)), float) / 255
    return np.asarray((djup * (1 - motiv)) ** installning["kurva"])


def skarpedjup(bild: Image.Image, installning: dict[str, Any]) -> Image.Image:
    """Blandar flera nivåer av linsoskärpa mjukt, pixel för pixel, efter djupkartan."""
    original = np.asarray(bild, float) / 255
    bredd = bild.size[0]
    antal = installning["nivaer"]
    radier = [
        round(n * installning["max_oskarpa"] * bredd / 1000) for n in np.linspace(0, 1, antal)
    ]
    lager = np.stack(
        [original] + [linsoskarpa(original, max(1, r), installning["hogdager"]) for r in radier[1:]]
    )
    position = djupkarta(bild, installning) * (antal - 1)
    nedre = np.clip(np.floor(position).astype(int), 0, antal - 2)
    andel = (position - nedre)[..., None]
    rad, kolumn = np.indices(nedre.shape)
    ut = lager[nedre, rad, kolumn] * (1 - andel) + lager[nedre + 1, rad, kolumn] * andel
    return Image.fromarray((ut * 255).round().astype(np.uint8))


def main() -> None:
    tolk = argparse.ArgumentParser(description=__doc__)
    tolk.add_argument("kalla", type=Path)
    tolk.add_argument("ut", type=Path)
    tolk.add_argument("installningar", type=Path)
    argument = tolk.parse_args()
    installning = tomllib.loads(argument.installningar.read_text(encoding="utf-8"))
    bild = beskar(argument.kalla, installning["beskarning"])
    skarpedjup(bild, installning["skarpedjup"]).save(argument.ut)
    print(f"Skrev {argument.ut} ({bild.size[0]}x{bild.size[1]})")


if __name__ == "__main__":
    main()
