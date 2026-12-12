"""Räknarna för begränsning av anrop i minnet, för den lokala servern och tester.

Räknarna raderas inte när fönstret är slut. Det räcker för en server som körs en kort stund.
"""

import threading


class MinnesBegransning:
    def __init__(self) -> None:
        self._antal: dict[str, int] = {}
        self._las = threading.Lock()

    def oka(self, nyckel: str, radera_efter: int) -> int:
        del radera_efter
        with self._las:
            self._antal[nyckel] = self._antal.get(nyckel, 0) + 1
            return self._antal[nyckel]
