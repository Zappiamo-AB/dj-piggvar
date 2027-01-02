"""Trafikvakten: schemat, Lambdan, rättigheterna och larmen (T458, US7, research R63).

EventBridge startar vakten var femte minut. Den läser CloudFronts mätvärden för produktionen och
testmiljön ihop, skriver `AnropPerTimme` och `BytesPerTimme` i namnrymden `DjPiggvar/Trafik` och
stänger båda distributionerna när en gräns för stopp är nådd. Larmen här mejlar ägaren vid ovanligt
mycket trafik och när vakten har slutat kontrollera.

Vaktens roll får ändra produktionens och testmiljöns distributioner. Därför används den inte av
någon annan funktion.
"""

import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_atgarder
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as mal
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_sns as sns
from constructs import Construct

HANTERARE = "djpiggvar.ingangar.lambda_trafikvakt.hantera"
NAMNRYMD = "DjPiggvar/Trafik"
ANROP_PER_TIMME = "AnropPerTimme"
BYTES_PER_TIMME = "BytesPerTimme"
MELLAN_KONTROLLERNA = Duration.minutes(5)
# Sex kontroller i rad, alltså 30 minuter, utan mätvärde betyder att vakten har slutat fungera.
UTEBLIVNA_KONTROLLER = 6
GRANSERNA = Path(__file__).resolve().parents[2] / "config" / "trafikvakt.toml"


@dataclass(frozen=True)
class Vaktinstallningar:
    """Det som vakten behöver från resten av appen."""

    lambda_paket: str
    distributioner: Sequence[cloudfront.Distribution]
    larmamne: sns.Topic


class Trafikvakt(Construct):
    def __init__(
        self, scope: Construct, construct_id: str, installningar: Vaktinstallningar
    ) -> None:
        super().__init__(scope, construct_id)
        self._larmamne = installningar.larmamne

        self.funktion = self._vaktens_funktion(installningar)
        self._ge_rattigheter(installningar.distributioner)
        events.Rule(
            self,
            "Schema",
            description="Startar trafikvakten",
            schedule=events.Schedule.rate(MELLAN_KONTROLLERNA),
            targets=[mal.LambdaFunction(self.funktion)],
        )
        self._larma_vid_mycket_trafik()
        self._larma_nar_vakten_har_slutat()

    def _vaktens_funktion(self, installningar: Vaktinstallningar) -> lambda_.Function:
        distributionernas_id = [d.distribution_id for d in installningar.distributioner]
        loggar = logs.LogGroup(
            self,
            "Loggar",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )
        return lambda_.Function(
            self,
            "Funktion",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler=HANTERARE,
            code=lambda_.Code.from_asset(installningar.lambda_paket),
            memory_size=256,
            timeout=Duration.minutes(1),
            log_group=loggar,
            environment={
                "DJPIGGVAR_DISTRIBUTIONER": ",".join(distributionernas_id),
                "DJPIGGVAR_LARMAMNE": self._larmamne.topic_arn,
            },
        )

    def _ge_rattigheter(self, distributioner: Sequence[cloudfront.Distribution]) -> None:
        """Bara de rättigheter som står i data-model §6."""
        satser = [
            # Att läsa mätvärden går inte att begränsa till en viss resurs i IAM.
            iam.PolicyStatement(actions=["cloudwatch:GetMetricStatistics"], resources=["*"]),
            iam.PolicyStatement(
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
                conditions={"StringEquals": {"cloudwatch:namespace": NAMNRYMD}},
            ),
            iam.PolicyStatement(
                actions=["cloudfront:GetDistribution", "cloudfront:UpdateDistribution"],
                resources=[d.distribution_arn for d in distributioner],
            ),
            iam.PolicyStatement(actions=["sns:Publish"], resources=[self._larmamne.topic_arn]),
        ]
        for sats in satser:
            self.funktion.add_to_role_policy(sats)

    def _larma_vid_mycket_trafik(self) -> None:
        """Larm när senaste timmens trafik når nivån för larm (US7-5).

        Ett uteblivet värde ändrar inte larmets läge, så att ägaren inte får ett nytt mejl för
        samma trafik när vakten har missat en kontroll.
        """
        nivaerna = tomllib.loads(GRANSERNA.read_text(encoding="utf-8"))["larm_timme"]
        for matvarde, niva in (
            (ANROP_PER_TIMME, nivaerna["anrop"]),
            (BYTES_PER_TIMME, nivaerna["byte"]),
        ):
            self._larma(
                cloudwatch.Alarm(
                    self,
                    f"Mycket{matvarde}",
                    alarm_description=f"Ovanligt mycket trafik: {matvarde} har nått {niva}",
                    metric=self._matvarde(matvarde, "Maximum"),
                    threshold=niva,
                    comparison_operator=(
                        cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD
                    ),
                    evaluation_periods=1,
                    treat_missing_data=cloudwatch.TreatMissingData.IGNORE,
                )
            )

    def _larma_nar_vakten_har_slutat(self) -> None:
        """Larm när vakten inte har skrivit något mätvärde på 30 minuter (US7-10)."""
        self._larma(
            cloudwatch.Alarm(
                self,
                "VaktenHarSlutat",
                alarm_description="Trafikvakten har inte kontrollerat trafiken på 30 minuter",
                metric=self._matvarde(ANROP_PER_TIMME, "SampleCount"),
                threshold=1,
                comparison_operator=cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD,
                evaluation_periods=UTEBLIVNA_KONTROLLER,
                treat_missing_data=cloudwatch.TreatMissingData.BREACHING,
            )
        )

    def _matvarde(self, namn: str, statistik: str) -> cloudwatch.Metric:
        return cloudwatch.Metric(
            namespace=NAMNRYMD, metric_name=namn, period=MELLAN_KONTROLLERNA, statistic=statistik
        )

    def _larma(self, larm: cloudwatch.Alarm) -> None:
        larm.add_alarm_action(cloudwatch_atgarder.SnsAction(self._larmamne))
