"""Statiska sidor i S3 bakom CloudFront, och /api/* till HTTP API:t (research R3).

Stacken använder bara det som ingår i CloudFronts plan Free (research R63): AWS färdiga policyer i
stället för egna, och ingen KeyValueStore. Säkerhetshuvudena följer contracts/sajt.md. Funktionen på
svaret sätter dem på sidorna, och API-Lambdan på sina egna svar.
Teststeget (research R29) skickar också `X-Robots-Tag: noindex` och svarar på /robots.txt
med en fil som stänger ute alla sökmotorer, direkt från CloudFront.

Produktionen svarar på flera namn (research R62). Namnen i zonen från DomanStack får ALIAS-poster
här, eftersom posterna behöver distributionen. De andra pekas hit hos GoDaddy (docs/drift.md).
Det första namnet är sajtens adress, och de övriga leder dit med 301 (US6-2).
"""

import json
import tomllib
from collections.abc import Sequence
from pathlib import Path

from aws_cdk import CfnOutput, RemovalPolicy, Stack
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
from stackar.steg_installningar import Steg, Zon

# Headern som CloudFront lägger till och Lambdan kontrollerar (T177, research R7).
URSPRUNGSHEADER = "x-djpiggvar-ursprung"

SAKERHETSHUVUDEN = Path(__file__).resolve().parents[2] / "config" / "sakerhetshuvuden.toml"

# Skriver om /sida/ till /sida/index.html och /sida till /sida/index.html.
#
# De övriga namnen i `domaner`, i dag bara www, leder till samma sida på sajtens namn (US6-2, R62).
# Det prövas först, så att en försvunnen DJ-sida på www leds vidare i två steg. Andra värdnamn, som
# CloudFronts egen adress, omdirigeras inte. 301 får sparas i en timme, så att bytet går att backa.
# Sidornas filer svarar också på de namnen. API:ts HTML-svar där hämtar dem från samma namn,
# och Content-Security-Policy blockerar en fil som omdirigeras till ett annat namn (US6-3, R62
# punkt 9).
#
# SAJTENS_NAMN och OVRIGA_NAMNEN byts mot stegets värden när stacken byggs.
OMSKRIVNING = """
const sajtensNamn = SAJTENS_NAMN;
const ovrigaNamnen = OVRIGA_NAMNEN;
const sidornasFiler = ['/css/', '/js/', '/fonts/', '/bilder/'];

function flyttadPermanent(headers) {
  return { statusCode: 301, statusDescription: 'Moved Permanently', headers: headers };
}

function skaTillSajtensNamn(request) {
  const arEnFil = sidornasFiler.some((katalog) => request.uri.startsWith(katalog));
  return ovrigaNamnen.includes(request.headers.host.value) && !arEnFil;
}

function tillSajtensNamn(request) {
  const fragestrang = request.rawQueryString();
  const slutet = fragestrang ? '?' + fragestrang : '';
  return flyttadPermanent({
    location: { value: 'https://' + sajtensNamn + request.uri + slutet },
    'cache-control': { value: 'max-age=3600' }
  });
}

function handler(event) {
  var request = event.request;
  var uri = request.uri;
  if (skaTillSajtensNamn(request)) {
    return tillSajtensNamn(request);
  }
  if (uri.endsWith('/')) {
    request.uri = uri + 'index.html';
  } else if (!uri.includes('.')) {
    request.uri = uri + '/index.html';
  }
  return request;
}
"""

# Sätter säkerhetshuvudena på sidorna och filerna (US7-2, R63). En DJ-sida som har försvunnit är
# ersatt av en markering i bucketen, med målet i metadatat `omdirigering`, och blir 301 (US4-7).
# Målet måste vara en adress på sajten. `//` och `/\` leder till en annan värd i webbläsaren.
# CloudFront kör inte funktionen när svaret är 400 eller högre.
#
# HUVUDEN byts mot stegets värden när stacken byggs.
SVARET = """
const huvuden = HUVUDEN;
const markeringen = 'x-amz-meta-omdirigering';

function arPaSajten(mal) {
  return mal.startsWith('/') && !mal.startsWith('//') && !mal.startsWith('/\\\\');
}

function handler(event) {
  const response = event.response;
  const markering = response.headers[markeringen];
  delete response.headers[markeringen];
  for (const namn in huvuden) {
    response.headers[namn] = { value: huvuden[namn] };
  }
  if (markering && arPaSajten(markering.value)) {
    response.statusCode = 301;
    response.statusDescription = 'Moved Permanently';
    response.headers.location = { value: markering.value };
  }
  return response;
}
"""

# Skriver besökarens IP-adress till API:t, för gränsen per avsändare (US7-3, R63). Ett värde som
# besökaren själv har skickat skrivs alltid över.
BESOKAREN = """
function handler(event) {
  const request = event.request;
  request.headers['x-djpiggvar-besokare'] = { value: event.viewer.ip };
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


def omskrivningens_kod(domaner: Sequence[str]) -> str:
    """Funktionens kod med stegets namn. Det första namnet är sajtens adress."""
    sajtens_namn, *ovriga_namnen = domaner
    return OMSKRIVNING.replace("SAJTENS_NAMN", json.dumps(sajtens_namn)).replace(
        "OVRIGA_NAMNEN", json.dumps(ovriga_namnen)
    )


def svarets_kod(testmiljo: bool) -> str:
    """Funktionens kod med stegets huvuden. Teststeget ska inte hamna i sökmotorer (R29)."""
    huvuden = dict(tomllib.loads(SAKERHETSHUVUDEN.read_text(encoding="utf-8"))["huvuden"])
    if testmiljo:
        huvuden["x-robots-tag"] = "noindex"
    return SVARET.replace("HUVUDEN", json.dumps(huvuden))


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
        self._dolj_omdirigeringslistan()
        sajt_origin = origins.S3BucketOrigin.with_origin_access_control(self.bucket)

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            **self._egna_domaner(steg.domaner, steg.certifikat_arn),  # type: ignore[arg-type]
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            default_behavior=self._sidornas_beteende(sajt_origin, steg),
            additional_behaviors={
                "/api/*": self._api_beteende(api_doman),
                **self._robots_for_test(steg.testmiljo, sajt_origin),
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

    def _dolj_omdirigeringslistan(self) -> None:
        """CloudFront får inte läsa listan, som har namnen på alla borttagna DJ:ar (R63)."""
        self.bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="OmdirigeringslistanArIntePublik",
                effect=iam.Effect.DENY,
                principals=[iam.ServicePrincipal("cloudfront.amazonaws.com")],
                actions=["s3:GetObject"],
                resources=[self.bucket.arn_for_objects("omdirigeringar.json")],
            )
        )

    def _sidornas_beteende(
        self, sajt_origin: cloudfront.IOrigin, steg: Steg
    ) -> cloudfront.BehaviorOptions:
        """Sidorna från bucketen, med cache, omskrivning, säkerhetshuvuden och omdirigeringar."""
        return cloudfront.BehaviorOptions(
            origin=sajt_origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            response_headers_policy=cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
            function_associations=[
                self._pa_anropet("Omskrivning", omskrivningens_kod(steg.domaner)),
                self._pa_svaret("Svaret", svarets_kod(steg.testmiljo)),
            ],
        )

    def _api_beteende(self, api_doman: str) -> cloudfront.BehaviorOptions:
        """/api/* till HTTP API:t, utan cache.

        Besökarens headers skickas vidare utom Host, eftersom API Gateway annars svarar 403.
        """
        return cloudfront.BehaviorOptions(
            origin=self._api_origin(api_doman),
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
            response_headers_policy=cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
            function_associations=[self._pa_anropet("Besokaren", BESOKAREN)],
        )

    def _pa_anropet(self, namn: str, kod: str) -> cloudfront.FunctionAssociation:
        """En funktion som körs på besökarens anrop."""
        return cloudfront.FunctionAssociation(
            function=self._funktion(namn, kod),
            event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
        )

    def _pa_svaret(self, namn: str, kod: str) -> cloudfront.FunctionAssociation:
        """En funktion som körs på svaret till besökaren."""
        return cloudfront.FunctionAssociation(
            function=self._funktion(namn, kod),
            event_type=cloudfront.FunctionEventType.VIEWER_RESPONSE,
        )

    def _funktion(self, namn: str, kod: str) -> cloudfront.Function:
        return cloudfront.Function(
            self,
            namn,
            code=cloudfront.FunctionCode.from_inline(kod),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
        )

    def _robots_for_test(
        self, testmiljo: bool, sajt_origin: cloudfront.IOrigin
    ) -> dict[str, cloudfront.BehaviorOptions]:
        """Teststegets /robots.txt, som stänger ute alla sökmotorer. Produktionen får inget."""
        if not testmiljo:
            return {}
        beteende = cloudfront.BehaviorOptions(
            origin=sajt_origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            response_headers_policy=cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
            function_associations=[self._pa_anropet("RobotsTest", ROBOTS_TEST)],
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
