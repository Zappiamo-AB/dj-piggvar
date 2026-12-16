"""Utkorgen som sparar varje mejl som en .eml-fil (T078)."""

import email
import email.policy
from email.message import EmailMessage
from pathlib import Path

import pytest

from djpiggvar.utskick.adaptrar.filutkorg import FilUtkorg
from djpiggvar.utskick.tillampning.portar import SandningMisslyckades


def _mejl(till: str, amne: str = "Hej") -> EmailMessage:
    meddelande = EmailMessage()
    meddelande["From"] = "djpiggvar@exempel.se"
    meddelande["To"] = till
    meddelande["Subject"] = amne
    meddelande.set_content("Innehåll")
    return meddelande


def test_mejlet_sparas_som_eml_i_en_katalog_som_skapas(tmp_path: Path) -> None:
    utkorg = tmp_path / "dist-dev" / "utkorg"

    meddelande_id = FilUtkorg(utkorg).skicka(_mejl("testa@exempel.se"))

    fil = utkorg / meddelande_id
    assert fil.suffix == ".eml"
    last = email.message_from_bytes(fil.read_bytes(), policy=email.policy.default)
    assert last["To"] == "testa@exempel.se"
    assert last["Subject"] == "Hej"


def test_tva_mejl_till_samma_adress_skriver_over_varandra_inte(tmp_path: Path) -> None:
    utkorg = FilUtkorg(tmp_path)

    forsta = utkorg.skicka(_mejl("testa@exempel.se", "Ett"))
    andra = utkorg.skicka(_mejl("testa@exempel.se", "Tva"))

    assert forsta != andra
    assert len(list(tmp_path.glob("*.eml"))) == 2


def test_tecken_som_inte_passar_i_ett_filnamn_byts_ut(tmp_path: Path) -> None:
    meddelande_id = FilUtkorg(tmp_path).skicka(_mejl("Testa <a/b@exempel.se>"))

    assert "/" not in meddelande_id
    assert (tmp_path / meddelande_id).is_file()


def test_katalog_som_inte_gar_att_skapa_ger_sandning_misslyckades(tmp_path: Path) -> None:
    fil_i_vagen = tmp_path / "ar-en-fil"
    fil_i_vagen.write_text("inte en katalog")

    with pytest.raises(SandningMisslyckades):
        FilUtkorg(fil_i_vagen / "utkorg").skicka(_mejl("testa@exempel.se"))
