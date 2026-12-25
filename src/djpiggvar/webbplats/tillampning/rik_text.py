"""Begränsad rik text från CMS:et som säker HTML (contracts/innehallsmodell.md).

Begränsad rik text har stycken (`<p>`), fetstil (`<strong>`), länkar (`<a href>`) och
punktlistor (`<ul>` och `<li>`). Inga rubriker och inga inbäddningar. Texten tolkas och skrivs
ut på nytt, så att bara de tillåtna taggarna kommer med och all annan text skrivs som text.
En annan tagg, ett annat attribut eller en länk som inte går till sajten, `https` eller
`mailto` stoppar bygget, eftersom skrivningar via API:t inte valideras i Studio (research R31).
Varje tagg måste stängas, i omvänd ordning mot hur den öppnades, och en länk som börjar
med `//` går till en annan värd och stoppar bygget. Det gör också en länk med `\\`, blanksteg
eller styrtecken, eftersom en webbläsare läser `\\` som `/` och tar bort tabbar och radbrytningar
ur adressen. En text utan stycken och listor blir ett stycke. Mallen skriver ut resultatet med
`safe`, eftersom det redan är säker HTML.
"""

from html import escape
from html.parser import HTMLParser

from djpiggvar.innehall import FelIInnehall

TILLATNA_TAGGAR = frozenset({"p", "strong", "a", "ul", "li"})
BLOCKTAGGAR = frozenset({"p", "ul"})
TILLATNA_LANKAR = ("/", "https://", "mailto:")
ANNAN_VARD = "//"
"""En länk som börjar så går till en annan värd, inte till sajten."""
BORJAN_I_FELET = 40
"""Så många tecken av texten som felet visar, så att redigeraren hittar den."""


def som_html(text: str) -> str:
    """Texten som HTML med bara de tillåtna taggarna."""
    tolk = _Tolk(text)
    tolk.feed(text)
    tolk.close()
    tolk.kontrollera_att_allt_ar_stangt()
    html = "".join(tolk.delar)
    if not tolk.har_block:
        html = f"<p>{html}</p>"
    return html


def _ar_tillatet_mal(mal: str) -> bool:
    """Sant för mål på sajten, https eller mailto, men inte för `//värd`."""
    if mal.startswith(ANNAN_VARD) or _har_tecken_som_webblasaren_tolkar(mal):
        return False
    return mal.startswith(TILLATNA_LANKAR)


def _har_tecken_som_webblasaren_tolkar(mal: str) -> bool:
    """Sant om målet har `\\`, blanksteg eller styrtecken, som kan ge en annan värd."""
    return any(tecken == "\\" or tecken.isspace() or not tecken.isprintable() for tecken in mal)


class _Tolk(HTMLParser):
    """Skriver ut de tillåtna taggarna och texten, och stoppar vid allt annat."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.text = text
        self.delar: list[str] = []
        self.har_block = False
        self.oppna: list[str] = []

    def kontrollera_att_allt_ar_stangt(self) -> None:
        """Stoppar bygget om någon tagg har öppnats men inte stängts."""
        if self.oppna:
            raise self._fel(f"taggen <{self.oppna[-1]}>, som inte stängs")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._kontrollera_taggen(tag)
        self.oppna.append(tag)
        self.har_block = self.har_block or tag in BLOCKTAGGAR
        if tag == "a":
            self.delar.append(f'<a href="{escape(self._lankens_mal(attrs))}">')
            return
        self._kontrollera_utan_attribut(tag, attrs)
        self.delar.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        self._kontrollera_taggen(tag)
        if not self.oppna or self.oppna.pop() != tag:
            raise self._fel(f"sluttaggen </{tag}>, som inte stänger den senast öppnade taggen")
        self.delar.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        self.delar.append(escape(data, quote=False))

    def _kontrollera_taggen(self, tag: str) -> None:
        if tag not in TILLATNA_TAGGAR:
            raise self._fel(f"taggen <{tag}>, som inte är tillåten i begränsad rik text")

    def _kontrollera_utan_attribut(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if attrs:
            raise self._fel(f"attributet {attrs[0][0]} i <{tag}>, som inte är tillåtet")

    def _lankens_mal(self, attrs: list[tuple[str, str | None]]) -> str:
        """Länkens `href`. Andra attribut och andra mål än de tillåtna stoppar bygget."""
        mal = dict(attrs).get("href") or ""
        har_bara_href = [namn for namn, _ in attrs] == ["href"]
        if not har_bara_href or not _ar_tillatet_mal(mal):
            raise self._fel("en länk som bara får ha href till sajten, https eller mailto")
        return mal

    def _fel(self, vad: str) -> FelIInnehall:
        borjan = self.text[:BORJAN_I_FELET]
        return FelIInnehall(f"Texten som börjar '{borjan}' har {vad}.")
