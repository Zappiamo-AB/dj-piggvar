---
name: "kodhalsa"
description: "Så körs kodhälsogrinden (CodeScene) på ändrade filer före commit och hur fynden rättas. Förladdas hos implementeraren och testskrivaren, och huvudagenten läser den när den själv skriver kod i infra/."
user-invocable: false
---

# Kodhälsa före commit

Kraven står i konstitutionen, princip III (`.specify/memory/constitution.md`), och i regel 9 i
`CLAUDE.md`. Den här skillen säger hur du uppfyller dem. Den upprepar inte gränserna.

## Så kör du granskningen

1. Kör `make check` först (testskrivaren: ruff på testfilerna). Granska inte en fil som
   ruff eller mypy ännu klagar på.
2. Kör `mcp__codescene__code_health_review` på varje kodfil du har skapat eller ändrat, en fil
   i taget, med filens absoluta sökväg. Testfiler räknas också: grinden i CI fällde en ny testfil
   med Bumpy Road Ahead (PR #90). Mallar, TOML och Markdown granskas inte.
3. Läs hela svaret, inte bara betyget. En kritisk regel fäller grinden även när betyget är
   högt, och det är därför `code_health_score` inte räcker.
4. Ska du ändra en fil som redan finns: granska den en gång innan du ändrar den, så att du
   vet vilket betyg den hade. Betyget får inte bli lägre.

## Så rättar du fynden

Vanliga fynd, och det som brukar lösa dem:

| Fynd | Åtgärd |
|------|--------|
| Bumpy Road Ahead (flera villkor eller loopar efter varandra i en funktion) | Lyft ut varje block till en egen funktion med ett namn som säger vad den avgör |
| Complex Method, Deep Nested Complexity | Vänd villkoren till tidiga `return`, och lyft ut det inre blocket |
| Complex Conditional | Ge villkoret ett namn: en liten funktion eller en variabel |
| Excess Number of Function Arguments | Samla argumenten som hör ihop i en `dataclass` |
| Large Method | Dela efter stegen funktionen gör. Varje steg blir en funktion |
| Code Duplication | Lyft ut det gemensamma, men bara om de två ställena ändras av samma skäl |

Rätta genom att göra koden enklare att läsa för en granskare som inte är Python-expert.
Dela inte en funktion på ett sätt som bara flyttar fyndet, och stäng inte av en regel.
Kör `make check` igen efter rättelserna (testskrivaren: ruff och de egna testerna), och
granska filen en gång till.

## Det du rapporterar

En rad per fil: sökvägen, betyget och kvarvarande fynd eller "inga fynd". Går verktyget inte
att nå, eller går ett fynd inte att rätta utan att ändra något utanför ditt område, skriver du
det. Då kör huvudagenten granskningen eller tar frågan till ägaren. Hitta inte på ett betyg.
