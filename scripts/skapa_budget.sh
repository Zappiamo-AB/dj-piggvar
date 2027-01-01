#!/usr/bin/env bash
# Skapar budgetlarmet (5 USD per månad, mejl vid 80 % och 100 %) med AWS CLI (research R16).
# Engångssteg (docs/drift.md): AWS Budgets är tillåtet i projektet, men inte via CloudFormation
# i us-east-1. Finns budgeten redan uppdateras beloppet och vad som räknas. Mejlen ändras då inte.
#
# Budgeten räknar förbrukningen före krediterna (US7-1, research R63). Annars visar den 0 USD så
# länge det finns krediter.
#
# Användning: AWS_PROFILE=zappiamo LARM_EPOST=djpiggvar@zappiamo.se scripts/skapa_budget.sh
set -euo pipefail

NAMN="djpiggvar-manadsbudget"
BELOPP="${BELOPP:-5}"
LARM_EPOST="${LARM_EPOST:-djpiggvar@zappiamo.se}"
KONTO=$(aws sts get-caller-identity --query Account --output text)
BUDGET="{\"BudgetName\":\"$NAMN\",\"BudgetType\":\"COST\",\"TimeUnit\":\"MONTHLY\",\"BudgetLimit\":{\"Amount\":\"$BELOPP\",\"Unit\":\"USD\"},\"CostTypes\":{\"IncludeCredit\":false}}"

if aws budgets describe-budget --account-id "$KONTO" --budget-name "$NAMN" >/dev/null 2>&1; then
  aws budgets update-budget --account-id "$KONTO" --new-budget "$BUDGET"
  echo "Uppdaterade budgeten $NAMN: $BELOPP USD per månad, före krediterna."
  exit 0
fi

notifiering() {
  printf '{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN","Threshold":%s,"ThresholdType":"PERCENTAGE"},"Subscribers":[{"SubscriptionType":"EMAIL","Address":"%s"}]}' "$1" "$LARM_EPOST"
}

aws budgets create-budget --account-id "$KONTO" \
  --budget "$BUDGET" \
  --notifications-with-subscribers "[$(notifiering 80),$(notifiering 100)]"
echo "Skapade budgeten $NAMN: $BELOPP USD per månad före krediterna, larm till $LARM_EPOST vid 80 % och 100 %."
