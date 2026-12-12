"""Budgetlarm (research R16, constitution VII). AWS Budgets hanteras från us-east-1."""

from aws_cdk import Stack
from aws_cdk import aws_budgets as budgets
from constructs import Construct


class BudgetStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        larm_epost: str,
        budget_usd: float,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        budgets.CfnBudget(
            self,
            "Manadsbudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=budget_usd, unit="USD"),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        comparison_operator="GREATER_THAN",
                        notification_type="ACTUAL",
                        threshold=procent,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(
                            address=larm_epost, subscription_type="EMAIL"
                        )
                    ],
                )
                for procent in (80, 100)
            ],
        )
