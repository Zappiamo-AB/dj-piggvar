"""Testerna mot testprojektet i Sanity (research R31, T157).

De kräver `SANITY_PROJEKT_ID` och `SANITY_TEST_TOKEN` och hoppar över sig själva utan dem, så
att `pytest` utan hemligheterna inte går mot nätet. Körs med `make test-sanity` och i
`sanity.yml`.
"""

import sys
from pathlib import Path

import pytest

KATALOG = Path(__file__).resolve().parent

sys.path.insert(0, str(KATALOG))

from klient import saknade_variabler  # noqa: E402


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    saknade = saknade_variabler()
    if not saknade:
        return
    hoppa_over = pytest.mark.skip(reason=f"Testerna mot Sanity kräver {', '.join(saknade)}")
    for test in items:
        if KATALOG in test.path.parents:
            test.add_marker(hoppa_over)
