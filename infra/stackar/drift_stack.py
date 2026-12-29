"""Drift: GitHub OIDC-roll, larmämne och SES-identitet (constitution VII).

Budgeten skapas med scripts/skapa_budget.sh.

OIDC-rollen får bara driftsätta via CDK:s bootstrap-roller, synka sajternas buckets och
invalidera distributionerna i båda stegen (research R29, T151), läsa sajtstackarnas utdata för
publiceringen (T116), och bara från main i repot.
GitHub anger repot med organisationens och repots id-nummer (`Organisation@id/repo@id`), som
inte går att återanvända om repot döps om eller tas bort. `github_oidc_repo` i cdk.json har
det formatet.

SES-identiteten gäller hela kontot i regionen och skapas därför här, en gång, och inte i
ApiStack, som finns i både test och produktion (research R4, R6, T188). Easy DKIM signerar för
domänen, och den egna MAIL FROM-domänen gör att domänens SPF-post inte behöver ändras.

OIDC-rollen får också skicka publiceringens felmejl via identiteten, men bara från företagets
adress i config/foretag.toml (US4-5, T116). Mottagarna begränsas inte, så att repo-variablerna
`PUBLICERING_MOTTAGARE` och `PUBLICERING_MOTTAGARE_TEST` kan ändras utan driftsättning
(ägarens beslut 2026-12-27).

Säkerhetskopiorna av innehållet har en egen bucket och en egen roll (`sakerhetskopia.py`, T117).
Innehållsreserven har en egen bucket som OIDC-rollen läser och skriver i (`innehallsreserv.py`,
T409), och rollen får läsa den här stackens utdata för bucketens namn.

Larmen på SES-kontots rykte ligger här av samma skäl (research R51 punkt 5, T329). Trösklarna
är de som AWS rekommenderar för larm, under nivåerna där AWS granskar eller pausar kontot.
"""

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_atgarder
from aws_cdk import aws_iam as iam
from aws_cdk import aws_ses as ses
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as prenumerationer
from constructs import Construct

from stackar.innehallsreserv import Innehallsreserv
from stackar.mejlutskick import foretagets_adress
from stackar.sakerhetskopia import Sakerhetskopia
from stackar.site_stack import SiteStack
from stackar.steg_installningar import DRIFTSATTNINGSROLL, GITHUB_OIDC, LARMAMNE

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


class SesIdentitet(Construct):
    """Domänidentiteten i SES, med DKIM-posterna som utdata för GoDaddy (docs/drift.md §6).

    Läggs i DriftStack av app.py, så att stacken inte behöver ännu ett argument.
    """

    def __init__(self, scope: Construct, construct_id: str, *, doman: str) -> None:
        super().__init__(scope, construct_id)
        self.identitet = ses.EmailIdentity(
            self,
            "Identitet",
            identity=ses.Identity.domain(doman),
            dkim_signing=True,
            dkim_identity=ses.DkimIdentity.easy_dkim(ses.EasyDkimSigningKeyLength.RSA_2048_BIT),
            mail_from_domain=f"bounce.{doman}",
            mail_from_behavior_on_mx_failure=ses.MailFromBehaviorOnMxFailure.USE_DEFAULT_VALUE,
        )
        self._visa_dkim_poster()
        self._ge_publiceringen_felmejlet(doman)

    def _ge_publiceringen_felmejlet(self, doman: str) -> None:
        """OIDC-rollen får skicka felmejlet från företagets adress (T116).

        SES v2 med rått innehåll prövas mot `ses:SendRawEmail`, så satsen har båda åtgärderna
        (T261). Konstruktionen läggs i DriftStack av app.py, och där finns rollen.
        """
        stack = Stack.of(self)
        if not isinstance(stack, DriftStack):
            raise TypeError("SesIdentitet ska ligga i DriftStack")
        stack.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="Publiceringsfel",
                actions=["ses:SendEmail", "ses:SendRawEmail"],
                resources=[
                    stack.format_arn(service="ses", resource="identity", resource_name=doman)
                ],
                conditions={"StringEquals": {"ses:FromAddress": foretagets_adress(doman)}},
            )
        )

    def _visa_dkim_poster(self) -> None:
        """Utdata direkt i stacken, så att namnen blir SesDkim1Namn och inte får ett suffix."""
        stack = Stack.of(self)
        dkim_poster = (
            (self.identitet.dkim_dns_token_name1, self.identitet.dkim_dns_token_value1),
            (self.identitet.dkim_dns_token_name2, self.identitet.dkim_dns_token_value2),
            (self.identitet.dkim_dns_token_name3, self.identitet.dkim_dns_token_value3),
        )
        for nummer, (namn, varde) in enumerate(dkim_poster, start=1):
            CfnOutput(stack, f"SesDkim{nummer}Namn", value=namn)
            CfnOutput(stack, f"SesDkim{nummer}Varde", value=varde)
