"""Trafikvakten: trafiken in, mätvärdena, stoppet och mejlet ut (T452, US7-4 till US7-9, FR-062).

CloudFront, CloudWatch och SNS är moto. Gränssnittet mot AWS står i research R63, *Så fungerar
vakten*. Mejlet vid larm (US7-5) skickas av ett CloudWatch-larm på mätvärdena som vakten skriver,
så här prövas mätvärdena och att vakten inte mejlar själv. Larmen prövas i `tests/infra/`.

`Drift` sparar vaktens anrop till AWS, så att testerna kan pröva ordningen och parametrarna.
Den kan också neka en ändring av en distribution, vilket moto inte kan.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import boto3
import pytest
from botocore.client import BaseClient
from botocore.exceptions import ClientError
from moto import mock_aws
from moto.cloudfront import cloudfront_backends
from moto.core import DEFAULT_ACCOUNT_ID

from djpiggvar.ingangar import lambda_trafikvakt

REGION = "eu-north-1"
CLOUDFRONTS_REGION = "us-east-1"  # CloudFronts mätvärden finns bara där
GB = 10**9
PRODUKTIONENS_ADRESS = "djpiggvar.se"
TESTMILJONS_ADRESS = "test.djpiggvar.zappiamo.se"
ADRESSER = {"produktion": PRODUKTIONENS_ADRESS, "test": TESTMILJONS_ADRESS}
FOR_TIO_MINUTER_SEDAN = timedelta(minutes=10)
FOR_EN_HALVTIMME_SEDAN = timedelta(minutes=30)
FOR_TRE_KVART_SEDAN = timedelta(minutes=45)
FOR_FEM_TIMMAR_SEDAN = timedelta(hours=5)
FOR_TRETTIO_TIMMAR_SEDAN = timedelta(hours=30)
DATAPUNKTER_PER_ANROP = 1440  # CloudWatch nekar GetMetricStatistics som ger fler


@dataclass(frozen=True)
class Awsanrop:
    """Ett anrop som vakten gjorde till AWS."""

    operation: str
    parametrar: dict[str, Any]
    region: str


@dataclass
class Drift:
    """Produktionen, testmiljön och larmämnet i moto, och anropen från den senaste kontrollen."""

    produktion: str
    test: str
    amne: str
    gar_inte_att_stanga: set[str] = field(default_factory=set)
    anrop: list[Awsanrop] = field(default_factory=list)

    def kontrollera(self) -> None:
        """Kör vakten en gång, som EventBridge gör var femte minut."""
        self.anrop.clear()
        lambda_trafikvakt.hantera({}, None)

    def ta_emot(self, anrop: Awsanrop) -> None:
        """Sparar vaktens anrop och nekar en ändring av en distribution som inte går att stänga."""
        self.anrop.append(anrop)
        stoppas = anrop.operation == "UpdateDistribution"
        if stoppas and anrop.parametrar["Id"] in self.gar_inte_att_stanga:
            raise ClientError(
                {"Error": {"Code": "AccessDenied", "Message": "Nekad"}}, anrop.operation
            )

    def anrop_till(self, operation: str) -> list[Awsanrop]:
        return [anrop for anrop in self.anrop if anrop.operation == operation]

    def mejl(self) -> list[dict[str, Any]]:
        """Mejlen som vakten skickade till larmämnet vid den senaste kontrollen."""
        return [anrop.parametrar for anrop in self.anrop_till("Publish")]

    def matvarden(self) -> dict[str, float]:
        """Mätvärdena i `DjPiggvar/Trafik` som vakten skrev vid den senaste kontrollen."""
        return {
            varde["MetricName"]: varde["Value"]
            for anrop in self.anrop_till("PutMetricData")
            for varde in anrop.parametrar["MetricData"]
        }

    def ar_oppen(self, distribution: str) -> bool:
        svar = boto3.client("cloudfront").get_distribution(Id=distribution)
        return bool(svar["Distribution"]["DistributionConfig"]["Enabled"])

    def trafik(self, distribution: str, *, anrop: int = 0, byte: int = 0, sedan: timedelta) -> None:
        """Trafiken som CloudFront har räknat för en distribution, för en viss tid sedan."""
        for matvarde, antal in (("Requests", anrop), ("BytesDownloaded", byte)):
            boto3.client("cloudwatch", region_name=CLOUDFRONTS_REGION).put_metric_data(
                Namespace="AWS/CloudFront",
                MetricData=[
                    {
                        "MetricName": matvarde,
                        "Dimensions": [
                            {"Name": "DistributionId", "Value": distribution},
                            {"Name": "Region", "Value": "Global"},
                        ],
                        "Timestamp": datetime.now(UTC) - sedan,
                        "Value": antal,
                    }
                ],
            )

    def delad_trafik(self, *, anrop: int = 0, byte: int = 0, sedan: timedelta) -> None:
        """Trafiken delad på båda distributionerna, så att bara summan når en gräns."""
        self.trafik(self.produktion, anrop=anrop // 2, byte=byte // 2, sedan=sedan)
        self.trafik(self.test, anrop=anrop - anrop // 2, byte=byte - byte // 2, sedan=sedan)

    def andrad(self, distribution: str, *, sedan: timedelta) -> None:
        """Sätter `LastModifiedTime`, som moto inte ändrar själv."""
        tid = (datetime.now(UTC) - sedan).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        distributioner = cloudfront_backends[DEFAULT_ACCOUNT_ID]["aws"].distributions
        distributioner[distribution].last_modified_time = tid

    def oppnad_av_agaren(self, *, sedan: timedelta) -> None:
        """Båda distributionerna är öppna och ändrades senast när ägaren öppnade dem."""
        self.andrad(self.produktion, sedan=sedan)
        self.andrad(self.test, sedan=sedan)

    def oppna_bara(self, distribution: str, *, sedan: timedelta) -> None:
        """Ägaren öppnar en stängd distribution och låter den andra vara stängd."""
        cloudfront = boto3.client("cloudfront")
        svar = cloudfront.get_distribution(Id=distribution)
        cloudfront.update_distribution(
            Id=distribution,
            IfMatch=svar["ETag"],
            DistributionConfig={**svar["Distribution"]["DistributionConfig"], "Enabled": True},
        )
        self.andrad(distribution, sedan=sedan)

    def stoppad_av_vakten(self, *, sedan: timedelta) -> None:
        """Vakten har stängt båda distributionerna efter en attack."""
        self.delad_trafik(anrop=50_000, sedan=sedan)
        self.kontrollera()
        self.andrad(self.produktion, sedan=sedan)
        self.andrad(self.test, sedan=sedan)


def _ny_distribution(namn: str, *adresser: str, oppen: bool = True) -> str:
    svar = boto3.client("cloudfront").create_distribution(
        DistributionConfig={
            "CallerReference": namn,
            "Comment": namn,
            "Enabled": oppen,
            "Aliases": {"Quantity": len(adresser), "Items": list(adresser)},
            "Origins": {
                "Quantity": 1,
                "Items": [
                    {
                        "Id": "bucket",
                        "DomainName": f"{namn}.s3.eu-north-1.amazonaws.com",
                        "S3OriginConfig": {"OriginAccessIdentity": ""},
                    }
                ],
            },
            "DefaultCacheBehavior": {
                "TargetOriginId": "bucket",
                "ViewerProtocolPolicy": "redirect-to-https",
            },
        }
    )
    return str(svar["Distribution"]["Id"])


def _spara_vaktens_anrop(monkeypatch: pytest.MonkeyPatch, drift: Drift) -> None:
    """Varje anrop till AWS går först till `drift` och sedan till moto."""
    till_moto = BaseClient._make_api_call

    def _anropa(klient: BaseClient, operation: str, parametrar: dict[str, Any]) -> Any:
        drift.ta_emot(Awsanrop(operation, parametrar, klient.meta.region_name))
        return till_moto(klient, operation, parametrar)

    monkeypatch.setattr(BaseClient, "_make_api_call", _anropa)


@pytest.fixture
def drift(monkeypatch: pytest.MonkeyPatch) -> Iterator[Drift]:
    """Båda distributionerna är öppna och har ingen trafik än."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    with mock_aws():
        drift = Drift(
            produktion=_ny_distribution(
                "produktion", PRODUKTIONENS_ADRESS, f"www.{PRODUKTIONENS_ADRESS}"
            ),
            test=_ny_distribution("test", TESTMILJONS_ADRESS),
            amne=boto3.client("sns").create_topic(Name="djpiggvar-larm")["TopicArn"],
        )
        monkeypatch.setenv("DJPIGGVAR_DISTRIBUTIONER", f"{drift.produktion},{drift.test}")
        monkeypatch.setenv("DJPIGGVAR_LARMAMNE", drift.amne)
        _spara_vaktens_anrop(monkeypatch, drift)
        lambda_trafikvakt.starta.cache_clear()
        yield drift
        lambda_trafikvakt.starta.cache_clear()


def _text(mejl: dict[str, Any]) -> str:
    """Mejlets text med talen utan mellanrum, så att "50 000" blir "50000"."""
    return re.sub(r"(?<=\d)\s(?=\d)", "", str(mejl["Message"]))


def _rader_om_oppna(mejl: dict[str, Any]) -> str:
    """Raderna i mejlet som säger att en distribution fortfarande är öppen."""
    rader = str(mejl["Message"]).splitlines()
    return "\n".join(rad for rad in rader if re.search(r"fortfarande (är )?öppen", rad))


def _namns_med_adress_och_id(text: str, adress: str, distribution: str) -> bool:
    """En rad har både adressen och id:t. `www.djpiggvar.se` räknas inte som `djpiggvar.se`."""
    hela_adressen = re.compile(rf"(?<![\w.-]){re.escape(adress)}(?![\w-])")
    return any(distribution in rad and hela_adressen.search(rad) for rad in text.splitlines())


TIMGRANSER = [
    pytest.param({"anrop": 50_000}, r"50000", id="50000-anrop"),
    pytest.param({"byte": 20 * GB}, r"20\s?GB", id="20-GB"),
]
DYGNSGRANSER = [
    pytest.param({"anrop": 300_000}, r"300000", id="300000-anrop"),
    pytest.param({"byte": 30 * GB}, r"30\s?GB", id="30-GB"),
]


# US7-4: normal trafik


@pytest.mark.scenario("001", "us7_s4")
def test_us7_s4_strax_under_alla_granser_fortsatter_sajten_utan_mejl(drift: Drift) -> None:
    """9 999 anrop och 2 GB − 1 byte på en timme, 299 999 anrop och 30 GB − 1 byte på ett dygn."""
    drift.delad_trafik(anrop=9_999, byte=2 * GB - 1, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.delad_trafik(anrop=290_000, byte=28 * GB, sedan=FOR_FEM_TIMMAR_SEDAN)

    drift.kontrollera()

    assert drift.ar_oppen(drift.produktion)
    assert drift.ar_oppen(drift.test)
    assert drift.anrop_till("UpdateDistribution") == []
    assert drift.mejl() == []


@pytest.mark.scenario("001", "us7_s4")
def test_us7_s4_trafik_som_ar_aldre_an_ett_dygn_raknas_inte(drift: Drift) -> None:
    drift.delad_trafik(anrop=300_000, byte=30 * GB, sedan=FOR_TRETTIO_TIMMAR_SEDAN)

    drift.kontrollera()

    assert drift.ar_oppen(drift.produktion)
    assert drift.mejl() == []


# US7-5: ovanligt mycket trafik. Mejlet skickas av larmen på mätvärdena (T456).


@pytest.mark.scenario("001", "us7_s5")
@pytest.mark.parametrize(
    "trafik",
    [
        pytest.param({"anrop": 10_000, "byte": 0}, id="10000-anrop"),
        pytest.param({"anrop": 0, "byte": 2 * GB}, id="2-GB"),
        pytest.param({"anrop": 49_999, "byte": 20 * GB - 1}, id="strax-under-stoppet"),
    ],
)
def test_us7_s5_larmet_far_timmens_trafik_och_sajten_ar_oppen(
    drift: Drift, trafik: dict[str, int]
) -> None:
    """Mätvärdena är summan av båda distributionerna. Vakten mejlar inte själv, inte heller
    vid nästa kontroll."""
    drift.delad_trafik(**trafik, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.delad_trafik(anrop=1_000, byte=GB, sedan=FOR_FEM_TIMMAR_SEDAN)

    drift.kontrollera()
    forsta_mejlen = drift.mejl()
    drift.kontrollera()

    assert drift.matvarden() == {
        "AnropPerTimme": trafik["anrop"],
        "BytesPerTimme": trafik["byte"],
    }
    assert drift.ar_oppen(drift.produktion)
    assert drift.ar_oppen(drift.test)
    assert forsta_mejlen + drift.mejl() == []


def test_fr_062_matvardena_skrivs_i_larmens_namnrymd_och_region(drift: Drift) -> None:
    """Utan dimensioner, eftersom larmen gäller båda distributionerna ihop."""
    drift.kontrollera()

    anrop = drift.anrop_till("PutMetricData")
    varden = [varde for ett in anrop for varde in ett.parametrar["MetricData"]]
    assert {(ett.parametrar["Namespace"], ett.region) for ett in anrop} == {
        ("DjPiggvar/Trafik", REGION)
    }
    assert [varde.get("Dimensions", []) for varde in varden] == [[], []]


def test_fr_062_matvardena_skrivs_ocksa_utan_trafik(drift: Drift) -> None:
    """Annars går larmet om att vakten har slutat fungera (research R63)."""
    drift.kontrollera()

    assert drift.matvarden() == {"AnropPerTimme": 0, "BytesPerTimme": 0}


def test_fr_062_trafiken_lases_som_cloudfront_skriver_den(drift: Drift) -> None:
    """Moto godtar en läsning utan dimensionen `Region` och hur många datapunkter som helst.
    AWS svarar utan värden på den första och nekar den andra."""
    drift.kontrollera()

    lasningar = drift.anrop_till("GetMetricStatistics")
    last = {
        (
            lasning.region,
            lasning.parametrar["Namespace"],
            lasning.parametrar["MetricName"],
            frozenset((d["Name"], d["Value"]) for d in lasning.parametrar["Dimensions"]),
        )
        for lasning in lasningar
    }
    assert last == {
        (
            CLOUDFRONTS_REGION,
            "AWS/CloudFront",
            matvarde,
            frozenset({("DistributionId", distribution), ("Region", "Global")}),
        )
        for matvarde in ("Requests", "BytesDownloaded")
        for distribution in (drift.produktion, drift.test)
    }
    assert max(_datapunkter(lasning.parametrar) for lasning in lasningar) <= DATAPUNKTER_PER_ANROP


def _datapunkter(lasning: dict[str, Any]) -> float:
    tid: timedelta = lasning["EndTime"] - lasning["StartTime"]
    return tid.total_seconds() / lasning["Period"]


# US7-6 och US7-7: en gräns för stopp är nådd


def _kontrollera_stoppet(drift: Drift, grans: str, period: str) -> None:
    """Båda är stängda, och ett mejl säger gränsen, perioden och hur sajten öppnas igen."""
    assert not drift.ar_oppen(drift.produktion)
    assert not drift.ar_oppen(drift.test)
    (mejl,) = drift.mejl()
    assert mejl["TopicArn"] == drift.amne
    assert re.search(grans, _text(mejl))
    assert period in _text(mejl)
    assert "öppna" in _text(mejl).lower()
    assert "CloudFront" in _text(mejl)
    assert _namns_med_adress_och_id(mejl["Message"], PRODUKTIONENS_ADRESS, drift.produktion)
    assert _namns_med_adress_och_id(mejl["Message"], TESTMILJONS_ADRESS, drift.test)
    assert _rader_om_oppna(mejl) == ""


@pytest.mark.scenario("001", "us7_s6")
@pytest.mark.parametrize(("trafik", "grans"), TIMGRANSER)
def test_us7_s6_timgransen_stanger_bada_och_mejlar_agaren(
    drift: Drift, trafik: dict[str, int], grans: str
) -> None:
    drift.delad_trafik(**trafik, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    _kontrollera_stoppet(drift, grans, "timme")


@pytest.mark.scenario("001", "us7_s7")
@pytest.mark.parametrize(("trafik", "grans"), DYGNSGRANSER)
def test_us7_s7_dygnsgransen_stanger_bada_och_mejlar_agaren(
    drift: Drift, trafik: dict[str, int], grans: str
) -> None:
    """All trafik är äldre än en timme, så timgränsen är inte nådd."""
    drift.delad_trafik(**trafik, sedan=FOR_FEM_TIMMAR_SEDAN)

    drift.kontrollera()

    _kontrollera_stoppet(drift, grans, "dygn")


@pytest.mark.scenario("001", "us7_s6")
def test_us7_s6_mejlets_amnesrad_gar_att_skicka(drift: Drift) -> None:
    """SNS nekar en ämnesrad med å, ä och ö eller med 100 tecken eller fler. Moto gör det inte."""
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    amnesrad = drift.mejl()[0].get("Subject", "")
    assert amnesrad.isascii()
    assert len(amnesrad) < 100


@pytest.mark.scenario("001", "us7_s6")
def test_us7_s6_stoppet_andrar_bara_om_distributionen_ar_oppen(drift: Drift) -> None:
    """Resten av konfigurationen skickas oförändrad, med versionen som CloudFront kräver."""
    cloudfront = boto3.client("cloudfront")
    fore = cloudfront.get_distribution(Id=drift.produktion)
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    (stopp,) = [
        anrop.parametrar
        for anrop in drift.anrop_till("UpdateDistribution")
        if anrop.parametrar["Id"] == drift.produktion
    ]
    konfiguration = fore["Distribution"]["DistributionConfig"]
    assert stopp["DistributionConfig"] == {**konfiguration, "Enabled": False}
    assert stopp["IfMatch"] == fore["ETag"]


@pytest.mark.scenario("001", "us7_s6")
def test_us7_s6_matvardena_skrivs_fore_stoppet(drift: Drift) -> None:
    """Larmet går då också om stoppet misslyckas."""
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    skrivningar = [
        anrop.operation
        for anrop in drift.anrop
        if anrop.operation in {"PutMetricData", "UpdateDistribution"}
    ]
    assert drift.matvarden()["AnropPerTimme"] == 50_000
    assert skrivningar[-2:] == ["UpdateDistribution", "UpdateDistribution"]
    assert set(skrivningar[:-2]) == {"PutMetricData"}


@pytest.mark.scenario("001", "us7_s6")
def test_us7_s6_en_stangd_sajt_rors_inte_och_ger_inget_nytt_mejl(drift: Drift) -> None:
    """Mätvärdena skrivs ändå, så att larmet om att vakten har slutat fungera inte går."""
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.kontrollera()

    drift.kontrollera()

    assert drift.anrop_till("UpdateDistribution") == []
    assert drift.mejl() == []
    assert set(drift.matvarden()) == {"AnropPerTimme", "BytesPerTimme"}


@pytest.mark.scenario("001", "us7_s6")
def test_us7_s6_bara_den_som_ar_oppen_stangs(drift: Drift, monkeypatch: pytest.MonkeyPatch) -> None:
    stangd = _ny_distribution("redan-stangd", PRODUKTIONENS_ADRESS, oppen=False)
    monkeypatch.setenv("DJPIGGVAR_DISTRIBUTIONER", f"{stangd},{drift.test}")
    lambda_trafikvakt.starta.cache_clear()
    drift.trafik(drift.test, anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    andrade = [anrop.parametrar["Id"] for anrop in drift.anrop_till("UpdateDistribution")]
    assert andrade == [drift.test]
    assert len(drift.mejl()) == 1


def test_fr_062_ar_bada_stangda_skrivs_matvardet_0(drift: Drift) -> None:
    """Avstängningen tar några minuter, så en stängd sajt får trafik också efter stoppet."""
    drift.stoppad_av_vakten(sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.delad_trafik(anrop=50_000, byte=20 * GB, sedan=FOR_TIO_MINUTER_SEDAN)

    drift.kontrollera()

    assert drift.matvarden() == {"AnropPerTimme": 0, "BytesPerTimme": 0}


def test_fr_062_utan_egen_adress_skriver_mejlet_cloudfronts_domannamn(
    drift: Drift, monkeypatch: pytest.MonkeyPatch
) -> None:
    utan_adress = _ny_distribution("utan-adress")
    svar = boto3.client("cloudfront").get_distribution(Id=utan_adress)
    monkeypatch.setenv("DJPIGGVAR_DISTRIBUTIONER", utan_adress)
    lambda_trafikvakt.starta.cache_clear()
    drift.trafik(utan_adress, anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    (mejl,) = drift.mejl()
    domannamn = svar["Distribution"]["DomainName"]
    assert _namns_med_adress_och_id(mejl["Message"], domannamn, utan_adress)


# US7-8: ägaren har öppnat sajten igen


@pytest.mark.scenario("001", "us7_s8")
@pytest.mark.parametrize(("trafik", "_grans"), DYGNSGRANSER)
def test_us7_s8_trafiken_fore_oppnandet_stanger_inte_sajten_igen(
    drift: Drift, trafik: dict[str, int], _grans: str
) -> None:
    drift.delad_trafik(**trafik, sedan=FOR_FEM_TIMMAR_SEDAN)
    drift.oppnad_av_agaren(sedan=timedelta(hours=2))
    drift.delad_trafik(anrop=9_999, byte=2 * GB - 1, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    assert drift.ar_oppen(drift.produktion)
    assert drift.ar_oppen(drift.test)
    assert drift.mejl() == []


@pytest.mark.scenario("001", "us7_s8")
def test_us7_s8_en_ny_attack_efter_oppnandet_stanger_sajten_igen(drift: Drift) -> None:
    drift.oppnad_av_agaren(sedan=timedelta(hours=2))
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    assert not drift.ar_oppen(drift.produktion)
    assert not drift.ar_oppen(drift.test)


@pytest.mark.scenario("001", "us7_s8")
def test_us7_s8_larmet_och_stoppet_raknar_bara_trafiken_efter_oppnandet(drift: Drift) -> None:
    """Också när trafiken före öppnandet är från samma timme."""
    drift.delad_trafik(anrop=50_000, byte=20 * GB, sedan=FOR_TRE_KVART_SEDAN)
    drift.oppnad_av_agaren(sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.delad_trafik(anrop=1_000, byte=GB, sedan=FOR_TIO_MINUTER_SEDAN)

    drift.kontrollera()

    assert drift.matvarden() == {"AnropPerTimme": 1_000, "BytesPerTimme": GB}
    assert drift.ar_oppen(drift.produktion)
    assert drift.ar_oppen(drift.test)
    assert drift.mejl() == []


@pytest.mark.scenario("001", "us7_s8")
@pytest.mark.parametrize(
    ("oppnad", "stangd"),
    [("produktion", "test"), ("test", "produktion")],
    ids=["bara-produktionen-oppnad", "bara-testmiljon-oppnad"],
)
def test_us7_s8_den_oppnade_forblir_oppen_nar_den_andra_ar_stangd(
    drift: Drift, oppnad: str, stangd: str
) -> None:
    """Den stängda har fått trafik över timmens och dygnets gräns efter stoppet, eftersom
    avstängningen tar några minuter. Varken stoppet eller larmet räknar den."""
    den_oppnade, den_stangda = getattr(drift, oppnad), getattr(drift, stangd)
    drift.stoppad_av_vakten(sedan=FOR_TRE_KVART_SEDAN)
    drift.trafik(den_stangda, anrop=300_000, byte=30 * GB, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.oppna_bara(den_oppnade, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.trafik(den_oppnade, anrop=1_000, byte=GB, sedan=FOR_TIO_MINUTER_SEDAN)

    drift.kontrollera()

    assert drift.ar_oppen(den_oppnade)
    assert not drift.ar_oppen(den_stangda)
    assert drift.mejl() == []
    assert drift.matvarden() == {"AnropPerTimme": 1_000, "BytesPerTimme": GB}


# US7-9: den ena går inte att stänga


@pytest.mark.scenario("001", "us7_s9")
@pytest.mark.parametrize(
    ("oppen", "stangd"),
    [("produktion", "test"), ("test", "produktion")],
    ids=["produktionen-oppen", "testmiljon-oppen"],
)
def test_us7_s9_den_andra_stangs_anda_och_mejlet_sager_vilken_som_ar_oppen(
    drift: Drift, oppen: str, stangd: str
) -> None:
    gar_inte, gar = getattr(drift, oppen), getattr(drift, stangd)
    drift.gar_inte_att_stanga.add(gar_inte)
    drift.delad_trafik(anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)

    drift.kontrollera()

    assert drift.ar_oppen(gar_inte)
    assert not drift.ar_oppen(gar)
    (mejl,) = drift.mejl()
    assert _namns_med_adress_och_id(_rader_om_oppna(mejl), ADRESSER[oppen], gar_inte)
    assert gar not in _rader_om_oppna(mejl)
    assert _namns_med_adress_och_id(mejl["Message"], ADRESSER[stangd], gar)


@pytest.mark.scenario("001", "us7_s9")
def test_us7_s9_vakten_forsoker_igen_och_mejlar_igen_tills_den_ar_stangd(drift: Drift) -> None:
    """Den öppna når själv gränsen. Den andra är stängd och rörs inte igen."""
    drift.gar_inte_att_stanga.add(drift.produktion)
    drift.trafik(drift.produktion, anrop=50_000, sedan=FOR_EN_HALVTIMME_SEDAN)
    drift.kontrollera()
    drift.andrad(drift.test, sedan=timedelta(minutes=5))

    drift.kontrollera()

    andrade = [anrop.parametrar["Id"] for anrop in drift.anrop_till("UpdateDistribution")]
    assert andrade == [drift.produktion]
    (mejl,) = drift.mejl()
    assert _namns_med_adress_och_id(_rader_om_oppna(mejl), PRODUKTIONENS_ADRESS, drift.produktion)

    drift.gar_inte_att_stanga.clear()
    drift.kontrollera()

    assert not drift.ar_oppen(drift.produktion)
    (mejl,) = drift.mejl()
    assert _rader_om_oppna(mejl) == ""
