#!/usr/bin/env bash
# Skapar budgetlarmet (5 USD per månad, mejl vid 80 % och 100 %) med AWS CLI (research R16).
# Engångssteg (docs/drift.md): AWS Budgets är tillåtet i projektet, men inte via CloudFormation
# i us-east-1. Skriptet gör inget om budgeten redan finns.
#
# Användning: AWS_PROFILE=zappiamo LARM_EPOST=djpiggvar@zappiamo.se scripts/skapa_budget.sh
set -euo pipefail

NAMN="djpiggvar-manadsbudget"
BELOPP="${BELOPP:-5}"
LARM_EPOST="${LARM_EPOST:-djpiggvar@zappiamo.se}"
KONTO=$(aws sts get-caller-identity --query Account --output text)

if aws budgets describe-budget --account-id "$KONTO" --budget-name "$NAMN" >/dev/null 2>&1; then
  echo "Budgeten $NAMN finns redan."
  exit 0
fi

notifiering() {
  printf '{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN","Threshold":%s,"ThresholdType":"PERCENTAGE"},"Subscribers":[{"SubscriptionType":"EMAIL","Address":"%s"}]}' "$1" "$LARM_EPOST"
}

aws budgets create-budget --account-id "$KONTO" \
  --budget "{\"BudgetName\":\"$NAMN\",\"BudgetType\":\"COST\",\"TimeUnit\":\"MONTHLY\",\"BudgetLimit\":{\"Amount\":\"$BELOPP\",\"Unit\":\"USD\"}}" \
  --notifications-with-subscribers "[$(notifiering 80),$(notifiering 100)]"
echo "Skapade budgeten $NAMN: $BELOPP USD per månad, larm till $LARM_EPOST vid 80 % och 100 %."
