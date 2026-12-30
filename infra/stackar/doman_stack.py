"""Zonen för djpiggvar.se i Route 53, med posterna för mejlen (US6, T422, research R62).

Domänen är registrerad hos Loopia, där ägaren byter till namnservrarna i stackens utdata en
gång. Zonen behålls när stacken tas bort, eftersom en ny zon får andra namnservrar.

Google Workspace tar emot mejlen till domänen. SES skickar sajtens mejl med en egen identitet,
och dess poster för DKIM och MAIL FROM läggs i zonen av CDK. Den gamla identiteten för
zappiamo.se ligger kvar i DriftStack tills avsändaren är bytt (T430).

Zonen har en egen stack, eftersom DriftStack redan beror på stegens sajtstackar.
"""

from dataclasses import dataclass

from aws_cdk import CfnOutput, Fn, RemovalPolicy, Stack
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ses as ses
from constructs import Construct

GOOGLES_MEJLSERVER = "smtp.google.com"
SPF_FOR_GOOGLE = "v=spf1 include:_spf.google.com ~all"


@dataclass(frozen=True)
class Zoninstallningar:
    doman: str
    # Hela TXT-värdet från Google Workspace. None: ägaren har inte fått det än (T423).
    google_verifiering: str | None
    dmarc_rapporter: str


class DomanStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        installningar: Zoninstallningar,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        self.zon = route53.PublicHostedZone(self, "Zon", zone_name=installningar.doman)
        self.zon.apply_removal_policy(RemovalPolicy.RETAIN)
        self._ta_emot_mejl_i_google_workspace(installningar.google_verifiering)
        self._begar_dmarc_rapporter(installningar.dmarc_rapporter)
        self._skicka_mejl_med_ses(installningar.doman)

        namnservrar = self.zon.hosted_zone_name_servers
        assert namnservrar is not None
        CfnOutput(self, "Namnservrar", value=Fn.join(" ", namnservrar))

    def _ta_emot_mejl_i_google_workspace(self, google_verifiering: str | None) -> None:
        """MX, och SPF i samma postmängd som Googles verifiering av domänen.

        Route 53 tillåter en postmängd per namn och typ, så båda TXT-värdena står i en.
        """
        route53.MxRecord(
            self,
            "GooglesMx",
            zone=self.zon,
            values=[route53.MxRecordValue(host_name=GOOGLES_MEJLSERVER, priority=1)],
        )
        varden = [SPF_FOR_GOOGLE]
        if google_verifiering:
            varden.append(google_verifiering)
        route53.TxtRecord(self, "SpfOchVerifiering", zone=self.zon, values=varden)

    def _begar_dmarc_rapporter(self, mottagare: str) -> None:
        """Rapporterna går till en annan domän, som godkänner det med en egen post (T423)."""
        route53.TxtRecord(
            self,
            "Dmarc",
            zone=self.zon,
            record_name="_dmarc",
            values=[f"v=DMARC1; p=none; rua=mailto:{mottagare}"],
        )

    def _skicka_mejl_med_ses(self, doman: str) -> None:
        ses.EmailIdentity(
            self,
            "Identitet",
            identity=ses.Identity.public_hosted_zone(self.zon),
            dkim_signing=True,
            dkim_identity=ses.DkimIdentity.easy_dkim(ses.EasyDkimSigningKeyLength.RSA_2048_BIT),
            mail_from_domain=f"bounce.{doman}",
            mail_from_behavior_on_mx_failure=ses.MailFromBehaviorOnMxFailure.USE_DEFAULT_VALUE,
        )
