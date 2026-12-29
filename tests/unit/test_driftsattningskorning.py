"""Körningen av ett helt jobb med låtsade kommandon (`driftsattningskorning.py`, T409).

Ett litet arbetsflöde prövar att stegens villkor, `continue-on-error`, `outputs` och de låtsade
kommandona fungerar som i GitHub Actions, så att testerna av `deploy.yml` och `publicera.yml`
går att lita på.
"""

import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

from driftsattningskorning import Jobb, Plan, Resultat, kor_jobbet  # noqa: E402

FLODET = """
on: push
jobs:
  test:
    outputs:
      kallan: ${{ steps.bygget.outputs.kallan }}
    steps:
      - uses: aws-actions/configure-aws-credentials@exempel
      - name: Hämta reserven
        run: |
          mkdir -p build
          BUCKET=$(aws cloudformation describe-stacks --stack-name DjPiggvarDrift \\
            --query "Stacks[0].Outputs[?OutputKey=='InnehallsreservBucketNamn'].OutputValue" \\
            --output text) || true
          aws s3 cp "s3://$BUCKET/test/sanity-svaret.json" build/reserven.json || true
      - run: scripts/paketera_lambda.sh
      - id: bygget
        run: scripts/bygg_med_reserv.sh build/reserven.json
      - working-directory: infra
        run: npx --no-install cdk deploy DjPiggvarTestSite --outputs-file ../build/cdk-test.json
      - if: steps.bygget.outputs.kallan != 'ingen'
        uses: ./.github/actions/driftsatt-sajt
        with:
          cdk-utdata: build/cdk-test.json
          stack: DjPiggvarTestSite
          foregaende-sitemap: build/driftsatt-sitemap-test.xml
      - if: steps.bygget.outputs.kallan == 'sanity'
        run: aws s3 cp build/sanity-svaret.json "s3://exempel-reserv/test/sanity-svaret.json"
      - continue-on-error: true
        run: uv run python scripts/publiceringsfel.py --steg Bygget
      - if: failure()
        run: uv run python scripts/efter_felet.py
      - run: uv run pytest tests/smoke
"""


def _kor(tmp_path: Path, plan: Plan) -> Resultat:
    fil = tmp_path / "flodet.yml"
    fil.write_text(FLODET, encoding="utf-8")
    return kor_jobbet(Jobb(fil, "test"), tmp_path / "jobb", plan=plan)


def test_jobbet_kor_stegen_i_ordning_och_lamnar_sina_utdata(tmp_path: Path) -> None:
    korningen = _kor(tmp_path, Plan())
    (sparad,) = korningen.sparade_reserver()

    assert korningen.lyckades
    assert korningen.utdata == {"kallan": "sanity"}
    assert korningen.med("bygg_med_reserv.sh")[0].filen_finns
    assert korningen.platsen("synka_sajt.sh") < korningen.handelser.index(sparad)
    assert korningen.med("efter_felet.py") == []


def test_ett_steg_vars_villkor_inte_galler_hoppas_over(tmp_path: Path) -> None:
    korningen = _kor(tmp_path, Plan(kallan="ingen"))

    assert korningen.lyckades
    assert korningen.med("synka_sajt.sh") == []
    assert korningen.med("cloudfront-keyvaluestore") == []
    assert korningen.sparade_reserver() == []


@pytest.mark.parametrize(
    "planen",
    [
        Plan(fallerar=(("describe-stacks",),)),
        Plan(reservens_bucket=""),
        Plan(reserven_finns=False),
    ],
    ids=["ratt", "bucket", "fil"],
)
def test_reserven_som_inte_gar_att_hamta_finns_inte(planen: Plan, tmp_path: Path) -> None:
    assert not _kor(tmp_path, planen).med("bygg_med_reserv.sh")[0].filen_finns


def test_efter_ett_fel_kors_bara_steg_med_en_statusfunktion(tmp_path: Path) -> None:
    korningen = _kor(tmp_path, Plan(fallerar=(("synka_sajt.sh",),)))

    assert not korningen.lyckades
    assert korningen.med("efter_felet.py")
    assert korningen.med("tests/smoke") == []
    assert korningen.sparade_reserver() == []


def test_continue_on_error_faller_inte_jobbet(tmp_path: Path) -> None:
    korningen = _kor(tmp_path, Plan(fallerar=(("publiceringsfel.py",),)))

    assert korningen.lyckades
    assert korningen.med("tests/smoke")
