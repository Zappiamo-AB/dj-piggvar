// En vanlig fråga med svar (contracts/innehallsmodell.md, *fraga*, FR-047).
import { defineArrayMember, defineField, defineType } from "sanity";
import { sprakRikText } from "./falt/rikText.ts";
import { sprakText } from "./falt/text.ts";

// Ämnena i FR-047, och `ovrigt` för frågor utanför dem.
const AMNEN = [
  "ingar",
  "uppsattning",
  "speltid",
  "musik",
  "formote",
  "framforhallning",
  "svarstid",
  "betalning",
  "avbokning",
  "reserv",
  "resor",
  "onskelatar",
  "ljus_och_ljud",
  "publiken",
  "forfragan",
  "ovrigt",
];

function referenser(name: string, title: string, typ: string) {
  return defineField({
    name,
    title,
    type: "array",
    of: [defineArrayMember({ type: "reference", to: [{ type: typ }] })],
  });
}

export const fraga = defineType({
  name: "fraga",
  title: "Vanlig fråga",
  type: "document",
  fields: [
    sprakText({ name: "fraga", title: "Fråga", min: 1, max: 150 }),
    sprakRikText({ name: "svar", title: "Svar", obligatorisk: true }),
    defineField({
      name: "amne",
      title: "Ämne",
      type: "string",
      options: { list: AMNEN },
      validation: (regel) => regel.required(),
    }),
    referenser("omraden", "Områden", "omrade"),
    referenser("eventtyper", "Eventtyper", "eventtyp"),
    defineField({
      name: "ordning",
      title: "Ordning",
      type: "number",
      validation: (regel) => regel.required(),
    }),
  ],
  orderings: [{ title: "Ordning", name: "ordning", by: [{ field: "ordning", direction: "asc" }] }],
  preview: { select: { title: "fraga.sv", subtitle: "amne" } },
});
