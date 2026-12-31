"""CDK-appen för DJ Piggvar (research R3, R4).

Alla stackar ligger i projektets region eu-north-1. Varje steg, test och produktion, har en
ApiStack och en SiteStack (stackar/steg.py, research R29). DriftStack och DomanStack, med zonen
för djpiggvar.se (research R62), är gemensamma.
Certifikatet för CloudFront och budgeten skapas med AWS CLI (scripts/skapa_certifikat.sh,
scripts/skapa_budget.sh), eftersom projektets regler inte tillåter CloudFormation i us-east-1.
"""

import os

import aws_cdk as cdk

from stackar.doman_stack import DomanStack, Zoninstallningar
from stackar.drift_stack import DriftStack, SesIdentitet
from stackar.grans import satt_grans
from stackar.steg import skapa_steg
from stackar.steg_installningar import Zon, steg_for_produktion, steg_for_test

app = cdk.App()
stockholm = cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region="eu-north-1")


def _kontext(nyckel: str) -> str | None:
    varde = app.node.try_get_context(nyckel)
    return str(varde) if varde else None


def _lista(nyckel: str) -> list[str]:
    """En lista i cdk.json. Saknas den stoppas syntesen med nyckelns namn i felet."""
    varde = app.node.try_get_context(nyckel)
    if not isinstance(varde, list):
        raise ValueError(f"{nyckel} i cdk.json ska vara en lista")
    return [str(post) for post in varde]


def _poster(nyckel: str) -> dict[str, str]:
    """DNS-poster i cdk.json, från namn till värde. Saknas de stoppas syntesen."""
    varde = app.node.try_get_context(nyckel)
    if not isinstance(varde, dict):
        raise ValueError(f"{nyckel} i cdk.json ska vara ett objekt med namn och värde per post")
    return {str(namn): str(post) for namn, post in varde.items()}


lambda_paket = str(_kontext("lambda_paket"))
ses_doman = str(_kontext("ses_doman"))
tillatna_mottagare = _lista("test_tillatna_mottagare")
zon = Zon(id=str(_kontext("zon_id")), namn=str(_kontext("ny_doman")))
produktion = skapa_steg(
    app,
    steg_for_produktion(_lista("domaner"), _kontext("certifikat_arn"), lambda_paket, zon),
    env=stockholm,
    ses_doman=ses_doman,
)
test = skapa_steg(
    app,
    steg_for_test(
        str(_kontext("test_doman")),
        _kontext("test_certifikat_arn"),
        lambda_paket,
        tillatna_mottagare,
    ),
    env=stockholm,
    ses_doman=ses_doman,
)
drift = DriftStack(
    app,
    "DjPiggvarDrift",
    github_oidc_repo=str(app.node.try_get_context("github_oidc_repo")),
    larm_epost=str(app.node.try_get_context("larm_epost")),
    sajter=[produktion.site, test.site],
    env=stockholm,
)
drift.lat_publiceringen_mejla(ses_doman)
# Identiteten för djpiggvar.se ligger i DomanStack. Den gamla är kvar tills den nya avsändaren är
# prövad i produktion (research R62 punkt 5, T431). Byts domänen här ersätts identiteten.
SesIdentitet(drift, "SesIdentitet", doman=str(_kontext("gammal_ses_doman")))
DomanStack(
    app,
    "DjPiggvarDoman",
    installningar=Zoninstallningar(
        doman=str(_kontext("ny_doman")),
        google_verifiering=_kontext("google_verifiering"),
        google_dkim=str(_kontext("google_dkim")),
        dmarc_rapporter=str(_kontext("dmarc_rapporter")),
        certifikatvalidering=_poster("certifikatvalidering"),
    ),
    env=stockholm,
)

cdk.Tags.of(app).add("projekt", "dj-piggvar")
satt_grans(app)
app.synth()
