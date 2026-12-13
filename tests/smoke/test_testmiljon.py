"""Röktester som bara gäller teststeget: sökmotorer stängs ute (research R29, T148)."""

from sajt import Sajt


def test_testmiljon_skickar_noindex(testsajt: Sajt) -> None:
    assert testsajt.hamta("/").huvuden["X-Robots-Tag"] == "noindex"


def test_testmiljons_robots_txt_stanger_ute_alla(testsajt: Sajt) -> None:
    svar = testsajt.hamta("/robots.txt")
    assert svar.status == 200
    assert svar.text.splitlines() == ["User-agent: *", "Disallow: /"]
