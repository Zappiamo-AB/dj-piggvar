"""Boundaryn på alla roller som appen skapar (T310, research R53 punkt 2).

CDK:s exekveringsroll får bara skapa och ändra roller som har boundaryn `djpiggvar-cdk-grans`.
Policyn skapas utanför CDK med scripts/skapa_exekveringspolicy.sh, så att exekveringsrollen
inte förvaltar den själv.
"""

import aws_cdk as cdk
from aws_cdk import aws_iam as iam

GRANS_NAMN = "djpiggvar-cdk-grans"


def satt_grans(app: cdk.App) -> None:
    """Lägg boundaryn på varje roll i appen, också de som CDK skapar själv.

    Policyn hämtas per stack, eftersom en construct för en policy måste ligga i en stack.
    """
    for stack in app.node.children:
        if isinstance(stack, cdk.Stack):
            grans = iam.ManagedPolicy.from_managed_policy_name(stack, "Grans", GRANS_NAMN)
            iam.PermissionsBoundary.of(stack).apply(grans)
