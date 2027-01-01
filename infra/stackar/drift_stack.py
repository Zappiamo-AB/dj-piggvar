"""Drift: GitHub OIDC-roll och larmämne (constitution VII).

Budgeten skapas med scripts/skapa_budget.sh.

OIDC-rollen får bara driftsätta via CDK:s bootstrap-roller, synka sajternas buckets och
invalidera distributionerna i båda stegen (research R29, T151), läsa sajtstackarnas utdata för
publiceringen (T116), och bara från main i repot.
GitHub anger repot med organisationens och repots id-nummer (`Organisation@id/repo@id`), som
inte går att återanvända om repot döps om eller tas bort. `github_oidc_repo` i cdk.json har
det formatet.

OIDC-rollen får också skicka publiceringens felmejl via SES-identiteten för djpiggvar.se, som
ligger i DomanStack (research R62), men bara från företagets adress i config/foretag.toml (US4-5,
T116). Mottagarna begränsas inte, så att
repo-variablerna `PUBLICERING_MOTTAGARE` och `PUBLICERING_MOTTAGARE_TEST` kan ändras utan
driftsättning (ägarens beslut 2026-12-27).

Säkerhetskopiorna av innehållet har en egen bucket och en egen roll (`sakerhetskopia.py`, T117).
Innehållsreserven har en egen bucket som OIDC-rollen läser och skriver i (`innehallsreserv.py`,
T409), och rollen får läsa den här stackens utdata för bucketens namn.

Larmen på SES-kontots rykte gäller hela kontot i regionen och ligger därför här, en gång, och inte
i ApiStack, som finns i både test och produktion (research R51 punkt 5, T329). Trösklarna
är de som AWS rekommenderar för larm, under nivåerna där AWS granskar eller pausar kontot.

Trafikvakten räknar trafiken till båda stegens sajter ihop och ligger därför också här
(`trafikvakt.py`, US7, research R63).
"""

from aws_cdk import Duration, Stack
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_atgarder
from aws_cdk import aws_iam as iam
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as prenumerationer
from constructs import Construct

from stackar.innehallsreserv import Innehallsreserv
from stackar.mejlutskick import foretagets_adress
from stackar.sakerhetskopia import Sakerhetskopia
from stackar.site_stack import SiteStack
from stackar.steg_installningar import DRIFTSATTNINGSROLL, GITHUB_OIDC, LARMAMNE
from stackar.trafikvakt import Trafikvakt, Vaktinstallningar

# Mätvärdet i SES och tröskeln för larm (research R51 punkt 5).
SES_RYKTE = (
    ("Studsar", "Reputation.BounceRate", 0.05),
    ("Klagomal", "Reputation.ComplaintRate", 0.001),
)


class DriftStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        github_oidc_repo: str,
        larm_epost: str,
        sajter: list[SiteStack],
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        self.larm = sns.Topic(self, "Larm", topic_name=LARMAMNE, display_name="DJ Piggvar larm")
        self.larm.add_subscription(prenumerationer.EmailSubscription(larm_epost))
        self._larma_om_ses_ryktet()

        leverantor = iam.OpenIdConnectProvider(
            self, "GithubOidc", url=f"https://{GITHUB_OIDC}", client_ids=["sts.amazonaws.com"]
        )
        self.driftsattningsroll = iam.Role(
            self,
            "GithubDriftsattning",
            role_name=DRIFTSATTNINGSROLL,
            assumed_by=iam.WebIdentityPrincipal(
                leverantor.open_id_connect_provider_arn,
                conditions={
                    "StringEquals": {
                        f"{GITHUB_OIDC}:aud": "sts.amazonaws.com",
                        f"{GITHUB_OIDC}:sub": f"repo:{github_oidc_repo}:ref:refs/heads/main",
                    },
                },
            ),
            description="GitHub Actions driftsätter DJ Piggvar från main",
        )
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="CdkBootstrapRoller",
                actions=["sts:AssumeRole"],
                resources=[f"arn:aws:iam::{self.account}:role/cdk-hnb659fds-*"],
            )
        )
        for sajt in sajter:
            sajt.bucket.grant_read_write(self.driftsattningsroll)
            sajt.bucket.grant_delete(self.driftsattningsroll)
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="Invalidering",
                actions=["cloudfront:CreateInvalidation", "cloudfront:GetInvalidation"],
                resources=[self._distributionens_arn(sajt) for sajt in sajter],
            )
        )
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="StackarnasUtdata",
                actions=["cloudformation:DescribeStacks"],
                resources=[self._stackens_arn(stack) for stack in (*sajter, self)],
            )
        )
        Innehallsreserv(self, "Innehallsreserv", roll=self.driftsattningsroll)
        Sakerhetskopia(self, "Sakerhetskopia", github=leverantor, github_oidc_repo=github_oidc_repo)

    def lat_publiceringen_mejla(self, ses_doman: str) -> None:
        """OIDC-rollen får skicka felmejlet från företagets adress (T116).

        SES v2 med rått innehåll prövas mot `ses:SendRawEmail`, så satsen har båda åtgärderna
        (T261). app.py anropar metoden, så att stacken inte behöver ännu ett argument.
        """
        identitet = self.format_arn(service="ses", resource="identity", resource_name=ses_doman)
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="Publiceringsfel",
                actions=["ses:SendEmail", "ses:SendRawEmail"],
                resources=[identitet],
                conditions={"StringEquals": {"ses:FromAddress": foretagets_adress(ses_doman)}},
            )
        )

    def vakta_trafiken(self, lambda_paket: str, sajter: list[SiteStack]) -> None:
        """Trafikvakten larmar och stänger sajterna vid en attack (T458).

        app.py anropar metoden, så att stacken inte behöver ännu ett argument.
        """
        Trafikvakt(
            self,
            "Trafikvakt",
            Vaktinstallningar(
                lambda_paket=lambda_paket,
                distributioner=[sajt.distribution for sajt in sajter],
                larmamne=self.larm,
            ),
        )

    def _larma_om_ses_ryktet(self) -> None:
        """Larm när andelen studsar eller klagomål når tröskeln (T329)."""
        for namn, matvarde, troskel in SES_RYKTE:
            larm = cloudwatch.Metric(
                namespace="AWS/SES",
                metric_name=matvarde,
                period=Duration.hours(1),
                statistic="Maximum",
            ).create_alarm(
                self,
                f"SesRykte{namn}",
                alarm_description=f"SES-kontots {matvarde} har nått {troskel}",
                threshold=troskel,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                evaluation_periods=1,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            larm.add_alarm_action(cloudwatch_atgarder.SnsAction(self.larm))

    def _stackens_arn(self, stack: Stack) -> str:
        """Publiceringen läser stackens utdata med describe-stacks (T116, ägarens beslut)."""
        return self.format_arn(
            service="cloudformation", resource="stack", resource_name=f"{stack.stack_name}/*"
        )

    def _distributionens_arn(self, sajt: SiteStack) -> str:
        distribution_id = sajt.distribution.distribution_id
        return f"arn:aws:cloudfront::{self.account}:distribution/{distribution_id}"
