"""Hittar projektets filer både i repot och i Lambda-paketet."""

from pathlib import Path

BAS_URL = "https://djpiggvar.zappiamo.se"


def projektrot() -> Path:
    """Första katalogen uppåt som har content/sv/ui.toml (repots rot eller /var/task)."""
    for katalog in Path(__file__).resolve().parents:
        if (katalog / "content" / "sv" / "ui.toml").exists():
            return katalog
    raise FileNotFoundError("Hittar inte content/sv/ui.toml ovanför paketet.")
