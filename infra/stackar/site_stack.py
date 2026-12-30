"""Statiska sidor i S3 bakom CloudFront, och /api/* till HTTP API:t (research R3).

Säkerhetshuvudena följer contracts/sajt.md. `frame-src` för musiktjänsterna läggs till i US5.
Teststeget (research R29) skickar också `X-Robots-Tag: noindex` och svarar på /robots.txt
med en fil som stänger ute alla sökmotorer, direkt från CloudFront.

Produktionen svarar på flera namn (research R62). Namnen i zonen från DomanStack får ALIAS-poster
här, eftersom posterna behöver distributionen. De andra pekas hit hos GoDaddy (docs/drift.md).
Det första namnet är sajtens adress, och de övriga leder dit med 301 (US6-2).
"""

import json
from collections.abc import Sequence

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_iam as iam
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_route53_targets as targets
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from stackar.api_stack import URSPRUNGSHEMLIGHET
from stackar.steg_installningar import DRIFTSATTNINGSROLL, Steg, Zon

# Headern som CloudFront lägger till och Lambdan kontrollerar (T177, research R7).
URSPRUNGSHEADER = "x-djpiggvar-ursprung"

INNEHALLSPOLICY = (
    "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; "
    "base-uri 'self'; object-src 'none'"
)

# Skriver om /sida/ till /sida/index.html och /sida till /sida/index.html. En DJ-sida som har
# försvunnit och finns som nyckel i KeyValueStore besvaras med 301 till Om oss (US4-7, R21).
# Nyckeln är sidans adress med / sist, så /dj/x, /dj/x/ och /dj/x/index.html ger samma nyckel.
#
# De gamla namnen leder till samma sida på sajtens namn (US6-2, R62). Det prövas först, så att en
# försvunnen DJ-sida på ett gammalt namn leds vidare i två steg. Andra värdnamn, som CloudFronts
# egen adress, omdirigeras inte. 301 får sparas i en timme, så att bytet går att backa.
# Sidornas filer svarar också på de gamla namnen. API:ts HTML-svar där hämtar dem från samma namn,
# och INNEHALLSPOLICY blockerar en fil som omdirigeras till ett annat namn (US6-3, R62 punkt 9).
#
# KVS_ID, SAJTENS_NAMN och GAMLA_NAMNEN byts mot stegets värden när stacken byggs.
OMSKRIVNING = """
import cf from 'cloudfront';

const omdirigeringar = cf.kvs('KVS_ID');
const sajtensNamn = SAJTENS_NAMN;
const gamlaNamnen = GAMLA_NAMNEN;
const sidornasFiler = ['/css/', '/js/', '/fonts/', '/bilder/'];

function flyttadPermanent(headers) {
  return { statusCode: 301, statusDescription: 'Moved Permanently', headers: headers };
}

function skaTillSajtensNamn(request) {
  const arEnFil = sidornasFiler.some((katalog) => request.uri.startsWith(katalog));
  return gamlaNamnen.includes(request.headers.host.value) && !arEnFil;
}

function tillSajtensNamn(request) {
  const fragestrang = request.rawQueryString();
  const slutet = fragestrang ? '?' + fragestrang : '';
  return flyttadPermanent({
    location: { value: 'https://' + sajtensNamn + request.uri + slutet },
    'cache-control': { value: 'max-age=3600' }
  });
}

async function forsvunnenDjSida(uri) {
  if (!uri.startsWith('/dj/')) {
    return false;
  }
  var adress = uri.endsWith('/index.html') ? uri.slice(0, -'index.html'.length) : uri;
  var nyckel = adress.endsWith('/') ? adress : adress + '/';
  return await omdirigeringar.exists(nyckel);
}

async function handler(event) {
  var request = event.request;
  var uri = request.uri;
  if (skaTillSajtensNamn(request)) {
    return tillSajtensNamn(request);
  }
  if (await forsvunnenDjSida(uri)) {
    return flyttadPermanent({ location: { value: '/om-oss/' } });
  }
  if (uri.endsWith('/')) {
    request.uri = uri + 'index.html';
  } else if (!uri.includes('.')) {
    request.uri = uri + '/index.html';
  }
  return request;
}
"""

# Teststegets robots.txt, som CloudFront svarar med utan att fråga bucketen.
ROBOTS_TEST = """
function handler(event) {
  return {
    statusCode: 200,
    statusDescription: 'OK',
    headers: {
      'content-type': { value: 'text/plain; charset=utf-8' },
      'x-robots-tag': { value: 'noindex' }
    },
    body: { encoding: 'text', data: 'User-agent: *\\nDisallow: /\\n' }
  };
}
"""


class SiteStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, steg: Steg, api_doman: str, **kwargs: object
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
        self.omdirigeringar = cloudfront.KeyValueStore(
            self,
            "Omdirigeringar",
            comment="DJ-sidor som har försvunnit, med 301 till /om-oss/ (research R21)",
        )
        self._ge_driftsattningen_omdirigeringarna()
        sakerhetshuvuden = self._sakerhetshuvuden(steg.testmiljo)
        sajt_origin = origins.S3BucketOrigin.with_origin_access_control(self.bucket)

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            **self._egna_domaner(steg.domaner, steg.certifikat_arn),  # type: ignore[arg-type]
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            default_behavior=self._sidornas_beteende(sajt_origin, sakerhetshuvuden, steg.domaner),
            additional_behaviors={
                "/api/*": self._api_beteende(api_doman, sakerhetshuvuden),
                **self._robots_for_test(steg.testmiljo, sajt_origin, sakerhetshuvuden),
            },
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403, response_http_status=404, response_page_path="/404.html"
                ),
                cloudfront.ErrorResponse(
                    http_status=404, response_http_status=404, response_page_path="/404.html"
                ),
            ],
        )

        if steg.zon and steg.certifikat_arn:
            self._peka_namnen_hit(steg.domaner, steg.zon)

        CfnOutput(self, "SajtBucketNamn", value=self.bucket.bucket_name)
        CfnOutput(self, "DistributionId", value=self.distribution.distribution_id)
        CfnOutput(self, "DistributionDoman", value=self.distribution.distribution_domain_name)
        CfnOutput(self, "OmdirigeringarArn", value=self.omdirigeringar.key_value_store_arn)

    def _ge_driftsattningen_omdirigeringarna(self) -> None:
        """OIDC-rollen får läsa och skriva i den här stegets store, och bara i den (R21 punkt 3).

        Policyn ligger här och inte i DriftStack, så att DriftStack inte importerar storens ARN
        från en sajtstack som driftsätts först efter den. Namnet har stackens namn, eftersom
        teststegets och produktionens policyer sitter på samma roll (T373).
        """
        iam.Policy(
            self,
            "DriftsattningensOmdirigeringar",
            policy_name=f"{self.stack_name}-omdirigeringar",
            roles=[iam.Role.from_role_name(self, "Driftsattningsroll", DRIFTSATTNINGSROLL)],
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "cloudfront-keyvaluestore:DescribeKeyValueStore",
                        "cloudfront-keyvaluestore:ListKeys",
                        "cloudfront-keyvaluestore:UpdateKeys",
                    ],
                    resources=[self.omdirigeringar.key_value_store_arn],
                )
            ],
        )

    def _omskrivningens_kod(self, domaner: Sequence[str]) -> str:
        """Funktionens kod med stegets store och namn. Det första namnet är sajtens adress."""
        sajtens_namn, *gamla_namnen = domaner
        return (
            OMSKRIVNING.replace("KVS_ID", self.omdirigeringar.key_value_store_id)
            .replace("SAJTENS_NAMN", json.dumps(sajtens_namn))
            .replace("GAMLA_NAMNEN", json.dumps(gamla_namnen))
        )

    def _sidornas_beteende(
        self,
        sajt_origin: cloudfront.IOrigin,
        sakerhetshuvuden: cloudfront.IResponseHeadersPolicy,
        domaner: Sequence[str],
    ) -> cloudfront.BehaviorOptions:
        """Sidorna från bucketen, med cache, omskrivning och omdirigeringarna."""
        omskrivning = cloudfront.Function(
            self,
            "Omskrivning",
            code=cloudfront.FunctionCode.from_inline(self._omskrivningens_kod(domaner)),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
            key_value_store=self.omdirigeringar,
        )
        return cloudfront.BehaviorOptions(
            origin=sajt_origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            response_headers_policy=sakerhetshuvuden,
            function_associations=[
                cloudfront.FunctionAssociation(
                    function=omskrivning,
                    event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
                )
            ],
        )

    def _api_beteende(
        self, api_doman: str, sakerhetshuvuden: cloudfront.IResponseHeadersPolicy
    ) -> cloudfront.BehaviorOptions:
        """/api/* till HTTP API:t, utan cache."""
        return cloudfront.BehaviorOptions(
            origin=self._api_origin(api_doman),
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=self._api_headerpolicy(),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
            response_headers_policy=sakerhetshuvuden,
        )

    def _sakerhetshuvuden(self, testmiljo: bool) -> cloudfront.ResponseHeadersPolicy:
        """Säkerhetshuvudena enligt contracts/sajt.md, för både sidor och API."""
        return cloudfront.ResponseHeadersPolicy(
            self,
            "Sakerhetshuvuden",
            custom_headers_behavior=self._noindex_for_test(testmiljo),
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

    @staticmethod
    def _noindex_for_test(testmiljo: bool) -> cloudfront.ResponseCustomHeadersBehavior | None:
        """Teststeget ska inte hamna i sökmotorer (research R29). Produktionen får inget."""
        if not testmiljo:
            return None
        noindex = cloudfront.ResponseCustomHeader(
            header="X-Robots-Tag", value="noindex", override=True
        )
        return cloudfront.ResponseCustomHeadersBehavior(custom_headers=[noindex])

    def _robots_for_test(
        self,
        testmiljo: bool,
        sajt_origin: cloudfront.IOrigin,
        sakerhetshuvuden: cloudfront.IResponseHeadersPolicy,
    ) -> dict[str, cloudfront.BehaviorOptions]:
        """Teststegets /robots.txt, som stänger ute alla sökmotorer. Produktionen får inget."""
        if not testmiljo:
            return {}
        robots = cloudfront.Function(
            self,
            "RobotsTest",
            code=cloudfront.FunctionCode.from_inline(ROBOTS_TEST),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
        )
        beteende = cloudfront.BehaviorOptions(
            origin=sajt_origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            response_headers_policy=sakerhetshuvuden,
            function_associations=[
                cloudfront.FunctionAssociation(
                    function=robots, event_type=cloudfront.FunctionEventType.VIEWER_REQUEST
                )
            ],
        )
        return {"/robots.txt": beteende}

    def _peka_namnen_hit(self, domaner: Sequence[str], zon: Zon) -> None:
        """ALIAS-poster för IPv4 och IPv6 för de namn som ligger i zonen."""
        zonen = route53.PublicHostedZone.from_public_hosted_zone_attributes(
            self, "Zon", hosted_zone_id=zon.id, zone_name=zon.namn
        )
        mal = route53.RecordTarget.from_alias(targets.CloudFrontTarget(self.distribution))
        for namn in domaner:
            if not f".{namn}".endswith(f".{zon.namn}"):
                continue
            # Punkten sist gör namnet fullständigt, så att CDK inte lägger till zonens namn.
            route53.ARecord(self, f"A-{namn}", zone=zonen, record_name=f"{namn}.", target=mal)
            route53.AaaaRecord(self, f"Aaaa-{namn}", zone=zonen, record_name=f"{namn}.", target=mal)

    def _egna_domaner(
        self, domaner: Sequence[str], certifikat_arn: str | None
    ) -> dict[str, object]:
        """Namnen och certifikatet för distributionen, eller inget.

        Certifikatet skapas med AWS CLI i us-east-1 (scripts/skapa_certifikat.sh), eftersom
        projektets regler inte tillåter CloudFormation där. Utan ARN används CloudFronts
        egen domän, så att sajten kan driftsättas och testas innan DNS är klar.
        """
        if not certifikat_arn:
            return {}
        return {
            "domain_names": list(domaner),
            "certificate": acm.Certificate.from_certificate_arn(self, "Certifikat", certifikat_arn),
        }

    def _api_origin(self, api_doman: str) -> origins.HttpOrigin:
        """API Gateway, med den hemliga headern som visar att anropet kommer via CloudFront."""
        hemlighet = ssm.StringParameter.value_for_string_parameter(self, URSPRUNGSHEMLIGHET)
        return origins.HttpOrigin(
            api_doman,
            protocol_policy=cloudfront.OriginProtocolPolicy.HTTPS_ONLY,
            custom_headers={URSPRUNGSHEADER: hemlighet},
        )

    def _api_headerpolicy(self) -> cloudfront.OriginRequestPolicy:
        """Bara de headers API:t behöver, plus besökarens IP-adress (research R7).

        Host skickas inte vidare, eftersom API Gateway då svarar 403.
        """
        return cloudfront.OriginRequestPolicy(
            self,
            "ApiHeaders",
            header_behavior=cloudfront.OriginRequestHeaderBehavior.allow_list(
                "Accept", "Content-Type", "CloudFront-Viewer-Address"
            ),
            query_string_behavior=cloudfront.OriginRequestQueryStringBehavior.all(),
            cookie_behavior=cloudfront.OriginRequestCookieBehavior.none(),
        )
