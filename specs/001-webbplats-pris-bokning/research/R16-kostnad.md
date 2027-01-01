# R16. Kostnad (SC-007)

Del av [research för 001-webbplats-pris-bokning](../research.md).

Uppskattning vid 1 000 besök och 50 förfrågningar per månad, efter gratisnivåer:

| Tjänst | Kostnad |
|--------|---------|
| CloudFront (1 TB och 10 M anrop gratis varje månad) | 0 |
| S3 (< 10 MB) | < 0,01 USD |
| API Gateway HTTP API (cirka 10 000 anrop) | 0,01 USD |
| Lambda (gratis nivå 1 M anrop) | 0 |
| DynamoDB on-demand (< 1 MB, < 50 000 skrivningar) | < 0,10 USD |
| SES (cirka 100 mejl) | 0,01 USD |
| CloudWatch Logs (30 dagars retention), ett larm | < 0,20 USD |
| SNS e-post, Budgets (ett budgetlarm) | 0 |
| Sanity Free (revision 2, upp till 20 platser, 10 000 dokument) | 0 |
| GitHub Actions (publikt repo) | 0 |
| S3 för säkerhetskopior och bildcache (< 1 GB) | < 0,05 USD |
| **Summa** | **under 0,60 USD (cirka 6 kr) per månad** |

Nästa nivå hos Sanity (Growth) kostar 15 USD per plats och månad. Den behövs bara om roller
som begränsar redigerare blir ett krav (R18). Det ryms inte i målet på 50 kr.

Budgetlarm i AWS Budgets på 5 USD per månad, med avisering vid 80 % och 100 %.
Förbrukningen räknas före krediterna (R63).
