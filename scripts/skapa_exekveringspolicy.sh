#!/usr/bin/env bash
# Skapar eller uppdaterar boundaryn och CDK:s exekveringspolicy med AWS CLI (T310, research R53).
# Policyerna står i infra/policyer/. Exekveringsrollen förvaltar dem inte själv, så ägaren kör
# skriptet. Därefter görs bootstrap om med kommandot som skriptet skriver ut (docs/drift.md).
#
# Användning: AWS_PROFILE=zappiamo scripts/skapa_exekveringspolicy.sh
set -euo pipefail

KATALOG="$(cd "$(dirname "$0")/../infra/policyer" && pwd)"
KONTO=$(aws sts get-caller-identity --query Account --output text)

# Tar bort den äldsta versionen som inte är förvald, eftersom IAM tillåter högst fem.
rensa_versioner() {
  local arn="$1"
  local antal
  antal=$(aws iam list-policy-versions --policy-arn "$arn" --query 'length(Versions)' --output text)
  if [ "$antal" -ge 5 ]; then
    local aldsta
    aldsta=$(aws iam list-policy-versions --policy-arn "$arn" \
      --query 'Versions[?IsDefaultVersion==`false`] | sort_by(@, &CreateDate)[0].VersionId' --output text)
    aws iam delete-policy-version --policy-arn "$arn" --version-id "$aldsta"
  fi
}

# Skapar policyn, eller gör innehållet i filen till policyns förvalda version.
skapa_eller_uppdatera() {
  local namn="$1" fil="$2"
  local arn="arn:aws:iam::$KONTO:policy/$namn"
  if aws iam get-policy --policy-arn "$arn" >/dev/null 2>&1; then
    rensa_versioner "$arn"
    aws iam create-policy-version --policy-arn "$arn" \
      --policy-document "file://$fil" --set-as-default >/dev/null
    echo "Uppdaterade $namn."
  else
    aws iam create-policy --policy-name "$namn" --policy-document "file://$fil" >/dev/null
    echo "Skapade $namn."
  fi
}

skapa_eller_uppdatera djpiggvar-cdk-grans "$KATALOG/grans.json"
skapa_eller_uppdatera djpiggvar-cdk-exekvering "$KATALOG/exekvering.json"

echo
echo "Gör sedan om bootstrap (docs/drift.md):"
echo "  npx --no-install cdk bootstrap aws://$KONTO/eu-north-1 \\"
echo "    --cloudformation-execution-policies arn:aws:iam::$KONTO:policy/djpiggvar-cdk-exekvering"
