// Fälten som `sida`, `eventtyp` och `omrade` delar, och sektionen i deras `sektioner`
// (contracts/innehallsmodell.md, *sida*).
import { defineArrayMember, defineField, defineType } from "sanity";
import { sprakRikText } from "./falt/rikText.ts";
import { sprakText } from "./falt/text.ts";

export const sektion = defineType({
  name: "sektion",
  title: "Sektion",
  type: "object",
  fields: [
    sprakText({ name: "rubrik", title: "Rubrik", min: 1, max: 80 }),
    sprakRikText({ name: "text", title: "Text", obligatorisk: true }),
    defineField({ name: "bild", title: "Bild", type: "bild" }),
  ],
  preview: { select: { title: "rubrik.sv" } },
});

export const sidansFalt = [
  sprakText({ name: "titel", title: "Titel", min: 1, max: 60 }),
  sprakText({
    name: "beskrivning",
    title: "Beskrivning",
    description: "Meta-beskrivningen som sökmotorerna visar.",
    min: 50,
    max: 155,
  }),
  sprakText({ name: "rubrik", title: "Rubrik", description: "Sidans h1.", min: 1, max: 80 }),
  sprakText({ name: "ingress", title: "Ingress", max: 300 }),
  defineField({ name: "bild", title: "Bild", type: "bild" }),
  defineField({
    name: "sektioner",
    title: "Sektioner",
    type: "array",
    of: [defineArrayMember({ type: "sektion" })],
  }),
];
