"""Statiska sidor i S3 bakom CloudFront, och /api/* till HTTP API:t (research R3).

Säkerhetshuvudena följer contracts/sajt.md. `frame-src` för musiktjänsterna läggs till i US5.
"""

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_s3 as s3
from constructs import Construct

INNEHALLSPOLICY = (
    "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; "
    "base-uri 'self'; object-src 'none'"
)

# Skriver om /sida/ till /sida/index.html och /sida till /sida/index.html.
OMSKRIVNING = """
function handler(event) {
  var request = event.request;
  var uri = request.uri;
  if (uri.endsWith('/')) {
    request.uri = uri + 'index.html';
  } else if (!uri.includes('.')) {
    request.uri = uri + '/index.html';
  }
  return request;
}
"""


class SiteStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        doman: str,
        certifikat_arn: str | None,
        api_doman: str,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        self.bucket = s3.Bucket(
            self,
            "SajtBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        omskrivning = cloudfront.Function(
            self,
            "Omskrivning",
            code=cloudfront.FunctionCode.from_inline(OMSKRIVNING),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
        )

        sakerhetshuvuden = cloudfront.ResponseHeadersPolicy(
            self,
            "Sakerhetshuvuden",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_security_policy=cloudfront.ResponseHeadersContentSecurityPolicy(
                    content_security_policy=INNEHALLSPOLICY, override=True
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.days(365),
                    include_subdomains=True,
                    override=True,
                ),
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(override=True),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY, override=True
                ),
            ),
        )

        api_beteende = cloudfront.BehaviorOptions(
            origin=origins.HttpOrigin(api_doman),
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
            response_headers_policy=sakerhetshuvuden,
        )

        # Certifikatet skapas med AWS CLI i us-east-1 (scripts/skapa_certifikat.sh), eftersom
        # projektets regler inte tillåter CloudFormation där. Utan ARN används CloudFronts
        # egen domän, så att sajten kan driftsättas och testas innan DNS är klar.
        egen_doman: dict[str, object] = {}
        if certifikat_arn:
            egen_doman = {
                "domain_names": [doman],
                "certificate": acm.Certificate.from_certificate_arn(
                    self, "Certifikat", certifikat_arn
                ),
            }

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            **egen_doman,  # type: ignore[arg-type]
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(self.bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=sakerhetshuvuden,
                function_associations=[
                    cloudfront.FunctionAssociation(
                        function=omskrivning,
                        event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
                    )
                ],
            ),
            additional_behaviors={"/api/*": api_beteende},
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403, response_http_status=404, response_page_path="/404.html"
                ),
                cloudfront.ErrorResponse(
                    http_status=404, response_http_status=404, response_page_path="/404.html"
                ),
            ],
        )

        CfnOutput(self, "SajtBucketNamn", value=self.bucket.bucket_name)
        CfnOutput(self, "DistributionId", value=self.distribution.distribution_id)
        CfnOutput(self, "DistributionDoman", value=self.distribution.distribution_domain_name)
