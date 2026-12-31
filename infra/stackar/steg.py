"""Ett steg är sajten och API:t för en miljö: test eller produktion (research R29, T148).

Inställningarna per steg finns i stackar/steg_installningar.py. Mejlutskicket
(stackar/mejlutskick.py) läggs i stegets ApiStack, bredvid tabellen det läser strömmen från.
SES-identiteten i DomanStack och OIDC-rollen i DriftStack är gemensamma för båda stegen.
"""

from dataclasses import dataclass

import aws_cdk as cdk

from stackar.api_stack import ApiStack
from stackar.mejlutskick import Mejlinstallningar, Mejlutskick
from stackar.site_stack import SiteStack
from stackar.steg_installningar import Steg


@dataclass(frozen=True)
class StegetsStackar:
    api: ApiStack
    site: SiteStack


def skapa_steg(
    app: cdk.App, steg: Steg, *, env: cdk.Environment | None, ses_doman: str
) -> StegetsStackar:
    api = ApiStack(app, f"{steg.prefix}Api", steg=steg, env=env)
    mejl = Mejlinstallningar(steg.lambda_paket, ses_doman, steg.mejlmottagare, steg.dj_mottagare)
    Mejlutskick(api, "Mejlutskick", installningar=mejl, tabell=api.tabell)
    site = SiteStack(app, f"{steg.prefix}Site", steg=steg, api_doman=api.api_doman, env=env)
    return StegetsStackar(api=api, site=site)
