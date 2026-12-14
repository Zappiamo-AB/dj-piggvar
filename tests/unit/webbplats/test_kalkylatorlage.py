"""Kalkylatorlage, läget som sidan Pris och boka renderas med (T227).

Felet som inte hör till ett fält ligger under nyckeln `ALLMANT`. Mallen läser det genom
egenskapen `allmant_fel`, så att konstanten och mallen inte kan glida isär.
"""

from djpiggvar.webbplats.tillampning.pris_och_boka import ALLMANT, Kalkylatorlage

MEDDELANDE = "Priset har ändrats. Kontrollera det nya priset och skicka igen."
EPOSTFEL = "Skriv en giltig e-postadress, till exempel namn@exempel.se."
POSTNUMMERFEL = "Postnumret finns inte. Kontrollera att det stämmer."


def test_allmant_fel_ar_felet_under_nyckeln_allmant() -> None:
    lage = Kalkylatorlage(fel={ALLMANT: MEDDELANDE, "epost": EPOSTFEL})

    assert lage.allmant_fel == MEDDELANDE


def test_allmant_fel_saknas_nar_bara_falten_har_fel() -> None:
    lage = Kalkylatorlage(fel={"postnummer": POSTNUMMERFEL, "epost": EPOSTFEL})

    assert lage.allmant_fel is None


def test_allmant_fel_saknas_nar_sidan_byggs() -> None:
    assert Kalkylatorlage().allmant_fel is None


def test_det_allmanna_felet_ar_inte_ett_av_de_ovriga_felen() -> None:
    lage = Kalkylatorlage(fel={ALLMANT: MEDDELANDE, "epost": EPOSTFEL})

    assert lage.ovriga_fel == (EPOSTFEL,)
