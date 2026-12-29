"""Hittar projektets filer både i repot och i Lambda-paketet, och filen som bygget lämnar till
den lokala servern."""

from pathlib import Path

BAS_URL = "https://djpiggvar.zappiamo.se"
INNEHALLSKALLAN = Path("build") / "innehallskalla.txt"
"""Källan som sajten senast byggdes från, relativt arbetskatalogen. Bygget skriver filen och den
lokala servern läser den. Den ligger inte i dist/, eftersom dist/ publiceras (T380)."""


def projektrot() -> Path:
    """Första katalogen uppåt som har content/sv/ui.toml (repots rot eller /var/task)."""
    for katalog in Path(__file__).resolve().parents:
        if (katalog / "content" / "sv" / "ui.toml").exists():
            return katalog
    raise FileNotFoundError("Hittar inte content/sv/ui.toml ovanför paketet.")
