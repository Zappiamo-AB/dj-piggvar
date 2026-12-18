"""Mejlutskicket: strömmen från tabellen, mejl-Lambdan, kön och larmet (T077, T189).

DynamoDB Streams startar mejl-Lambdan för varje ny förfrågan (data-model §6, research R6).
Misslyckas ett anrop gör strömmen om det 10 gånger i högst 6 timmar och delar batchen, och
därefter läggs posten i kön för misslyckade utskick. Ett larm går till larmämnet så fort kön
inte är tom.

Mejl-Lambdan får bara skicka från företagets adress i config/foretag.toml, via SES-domänens
identitet (T256, T261). I teststeget får den bara skicka till SES-simulatorn och de tillåtna
mottagarna i infra/cdk.json (research R29, T189).

Larmämnet har ett fast namn i DriftStack, och ARN:et byggs här av namnet. En referens till
ämnet som objekt skulle ge en cykel mellan stackarna, eftersom DriftStack redan beror på
stegens stackar.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_atgarder
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as handelsekallor
from aws_cdk import aws_logs as logs
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from stackar.steg_installningar import LARMAMNE

MEJLHANTERARE = "djpiggvar.ingangar.lambda_utskick.hantera"
MEJL_LAMBDANS_RATTIGHETER = ("dynamodb:GetItem", "dynamodb:UpdateItem")
MEJL_LAMBDANS_MINNE_MB = 512
OMFORSOK = 10
LANGSTA_ALDER = Duration.hours(6)
MOTTAGARE = "ses:Recipients"
AVSANDARE = "ses:FromAddress"
FORETAG = Path(__file__).resolve().parents[2] / "config" / "foretag.toml"


def foretagets_adress(ses_doman: str) -> str:
    """Avsändaren i mejlen (config/foretag.toml). Den måste ligga i SES-identitetens domän."""
    adress = str(tomllib.loads(FORETAG.read_text(encoding="utf-8"))["epost"])
    if not adress.endswith(f"@{ses_doman}"):
        raise ValueError(f"Avsändaren i {FORETAG.name} ligger inte i SES-domänen {ses_doman}")
    return adress


@dataclass(frozen=True)
class Mejlinstallningar:
    lambda_paket: str
    ses_doman: str
    # None: ingen begränsning av mottagare (produktionen).
    mejlmottagare: tuple[str, ...] | None
    # None: DJ-mejlet går till företagets adress i config/foretag.toml (produktionen).
    dj_mottagare: str | None = None


class Mejlutskick(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        installningar: Mejlinstallningar,
        tabell: dynamodb.Table,
    ) -> None:
        super().__init__(scope, construct_id)

        self.funktion = self._mejlfunktion(installningar, tabell)
        tabell.grant(self.funktion, *MEJL_LAMBDANS_RATTIGHETER)
        self.funktion.add_to_role_policy(
            self._ses_sats(installningar.ses_doman, installningar.mejlmottagare)
        )

        self.ko = sqs.Queue(
            self,
            "MisslyckadeUtskick",
            retention_period=Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
        )
        self.funktion.add_event_source(self._strommen(tabell))
        self._larma_nar_kon_inte_ar_tom()

    def _mejlfunktion(
        self, installningar: Mejlinstallningar, tabell: dynamodb.Table
    ) -> lambda_.Function:
        loggar = logs.LogGroup(
            self,
            "MejlLoggar",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )
        return lambda_.Function(
            self,
            "MejlFunktion",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler=MEJLHANTERARE,
            code=lambda_.Code.from_asset(installningar.lambda_paket),
            memory_size=MEJL_LAMBDANS_MINNE_MB,
            timeout=Duration.seconds(30),
            log_group=loggar,
            environment=self._miljo(installningar, tabell),
        )

    @staticmethod
    def _miljo(installningar: Mejlinstallningar, tabell: dynamodb.Table) -> dict[str, str]:
        """Teststeget anger en egen mottagare för DJ-mejlet (T268)."""
        miljo = {"DJPIGGVAR_TABELL": tabell.table_name}
        if installningar.dj_mottagare is not None:
            miljo["DJPIGGVAR_DJ_MOTTAGARE"] = installningar.dj_mottagare
        return miljo

    def _ses_sats(
        self, ses_doman: str, mejlmottagare: tuple[str, ...] | None
    ) -> iam.PolicyStatement:
        """Rätten att skicka från företagets adress, i teststeget bara till vissa mottagare.

        SES v2 `SendEmail` med rått innehåll prövas mot `ses:SendRawEmail` på identiteten
        (SES felmeddelande 2026-12-18, T261), så satsen har båda åtgärderna. Villkoret på
        `ses:FromAddress` begränsar avsändaren (T256). Verifieras adressen senare som en egen
        identitet i SES kan rätten prövas mot den i stället, och då behöver den läggas till här.
        Null-villkoret nekar ett anrop utan
        mottagare, som `ForAllValues` annars släpper igenom (T189).
        """
        avsandare = foretagets_adress(ses_doman)
        identitet = Stack.of(self).format_arn(
            service="ses", resource="identity", resource_name=ses_doman
        )
        villkor: dict[str, dict[str, object]] = {"StringEquals": {AVSANDARE: avsandare}}
        if mejlmottagare is not None:
            villkor["ForAllValues:StringLike"] = {MOTTAGARE: list(mejlmottagare)}
            villkor["Null"] = {MOTTAGARE: "false"}
        return iam.PolicyStatement(
            actions=["ses:SendEmail", "ses:SendRawEmail"],
            resources=[identitet],
            conditions=villkor,
        )

    def _strommen(self, tabell: dynamodb.Table) -> handelsekallor.DynamoEventSource:
        """Bara nya förfrågningar startar Lambdan, inte dubblettnycklar och räknare."""
        nya_forfragningar = lambda_.FilterCriteria.filter(
            {
                "eventName": lambda_.FilterRule.is_equal("INSERT"),
                "dynamodb": {"Keys": {"pk": {"S": lambda_.FilterRule.begins_with("FORFRAGAN#")}}},
            }
        )
        return handelsekallor.DynamoEventSource(
            tabell,
            starting_position=lambda_.StartingPosition.TRIM_HORIZON,
            retry_attempts=OMFORSOK,
            max_record_age=LANGSTA_ALDER,
            bisect_batch_on_error=True,
            on_failure=handelsekallor.SqsDlq(self.ko),
            filters=[nya_forfragningar],
        )

    def _larma_nar_kon_inte_ar_tom(self) -> None:
        larm = self.ko.metric_approximate_number_of_messages_visible(
            period=Duration.minutes(5), statistic="Maximum"
        ).create_alarm(
            self,
            "KonInteTom",
            alarm_description="Ett mejl kunde inte skickas och ligger i kön",
            threshold=0,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            evaluation_periods=1,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        amne = sns.Topic.from_topic_arn(
            self, "Larmamne", Stack.of(self).format_arn(service="sns", resource=LARMAMNE)
        )
        larm.add_alarm_action(cloudwatch_atgarder.SnsAction(amne))
