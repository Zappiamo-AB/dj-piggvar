"""HTTP API och Lambda för /api/* (research R3, spårljuset i skiva 0).

DynamoDB, begränsning av anrop, Streams och mejl läggs till i US1 och US2.
"""

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integrationer
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct


class ApiStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, lambda_paket: str, **kwargs: object
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        loggar = logs.LogGroup(
            self,
            "ApiLoggar",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.api_funktion = lambda_.Function(
            self,
            "ApiFunktion",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler="djpiggvar.ingangar.lambda_api.hantera",
            code=lambda_.Code.from_asset(lambda_paket),
            memory_size=512,
            timeout=Duration.seconds(10),
            log_group=loggar,
        )

        self.http_api = apigw.HttpApi(
            self,
            "HttpApi",
            create_default_stage=True,
            default_integration=integrationer.HttpLambdaIntegration(
                "ApiIntegration", self.api_funktion
            ),
        )
        self.api_doman = f"{self.http_api.api_id}.execute-api.{self.region}.amazonaws.com"
