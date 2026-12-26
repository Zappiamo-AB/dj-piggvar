"""Testerna mot testprojektet i Sanity (research R31, T157).

De kräver `SANITY_PROJEKT_ID` och `SANITY_TEST_TOKEN` och hoppar över sig själva utan dem, så
att `pytest` utan hemligheterna inte går mot nätet. Körs med `make test-sanity` och i
`sanity.yml`.
"""

import os
import sys
from pathlib import Path

import pytest

KATALOG = Path(__file__).resolve().parent
MILJOVARIABLER = ("SANITY_PROJEKT_ID", "SANITY_TEST_TOKEN")

sys.path.insert(0, str(KATALOG))


def _saknade_variabler() -> list[str]:
    return [variabel for variabel in MILJOVARIABLER if not os.environ.get(variabel)]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    saknade = _saknade_variabler()
    if not saknade:
        return
    hoppa_over = pytest.mark.skip(reason=f"Testerna mot Sanity kräver {', '.join(saknade)}")
    for test in items:
        if KATALOG in test.path.parents:
            test.add_marker(hoppa_over)
