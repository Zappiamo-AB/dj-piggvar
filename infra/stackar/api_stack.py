"""HTTP API, Lambda och DynamoDB för /api/* (research R3, R7, data-model §6).

Tabellen (`djpiggvar`, i teststeget `djpiggvar-test`) har förfrågningarna, dubblettnycklarna och
räknarna för begränsning av anrop. Strömmen från tabellen startar mejlutskicket
(stackar/mejlutskick.py, T077), som stackar/steg.py lägger i den här stacken.
Lambdan svarar bara på anrop med den hemliga headern från CloudFront. Värdet läses från
SSM Parameter Store vid driftsättningen (scripts/skapa_ursprungshemlighet.sh, T177).
"""

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integrationer
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from stackar.steg_installningar import Steg

URSPRUNGSHEMLIGHET = "/djpiggvar/ursprungshemlighet"
GRANS_ANROP_PER_SEKUND = 20
GRANS_TOPP = 40
API_LAMBDANS_RATTIGHETER = ("dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:UpdateItem")
# En hel processorkärna. Första anropet efter en kall start tar då cirka 0,17 s i stället för
# 0,5 s (T186, docs/drift.md §5).
API_LAMBDANS_MINNE_MB = 1769


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        steg: Steg,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        self.tabell = dynamodb.Table(
            self,
            "Tabell",
            table_name=steg.tabellnamn,
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="radera_efter",
            stream=dynamodb.StreamViewType.NEW_IMAGE,
            removal_policy=RemovalPolicy.RETAIN,
        )
        self.api_funktion = self._api_funktion(steg.lambda_paket)
        self.tabell.grant(self.api_funktion, *API_LAMBDANS_RATTIGHETER)

        self.http_api = apigw.HttpApi(
            self,
            "HttpApi",
            create_default_stage=True,
            default_integration=integrationer.HttpLambdaIntegration(
                "ApiIntegration", self.api_funktion
            ),
        )
        self._begransa_hela_api_t()
        self.api_doman = f"{self.http_api.api_id}.execute-api.{self.region}.amazonaws.com"

    def _begransa_hela_api_t(self) -> None:
        """Gränsen för hela API:t mot kostnadsattacker (research R7).

        Sätts på det befintliga standardsteget. Ett nytt steg med namnet $default skulle krocka
        med det gamla när CloudFormation byter ut det.
        """
        steg = self.http_api.default_stage
        assert steg is not None
        cfn_steg = steg.node.default_child
        assert isinstance(cfn_steg, apigw.CfnStage)
        cfn_steg.default_route_settings = apigw.CfnStage.RouteSettingsProperty(
            throttling_rate_limit=GRANS_ANROP_PER_SEKUND,
            throttling_burst_limit=GRANS_TOPP,
        )

    def _api_funktion(self, lambda_paket: str) -> lambda_.Function:
        loggar = logs.LogGroup(
            self,
            "ApiLoggar",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )
        return lambda_.Function(
            self,
            "ApiFunktion",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler="djpiggvar.ingangar.lambda_api.hantera",
            code=lambda_.Code.from_asset(lambda_paket),
            memory_size=API_LAMBDANS_MINNE_MB,
            timeout=Duration.seconds(10),
            log_group=loggar,
            environment={
                "DJPIGGVAR_TABELL": self.tabell.table_name,
                "DJPIGGVAR_URSPRUNG": ssm.StringParameter.value_for_string_parameter(
                    self, URSPRUNGSHEMLIGHET
                ),
            },
        )
