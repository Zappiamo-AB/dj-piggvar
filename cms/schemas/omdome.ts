// Ett omdöme från en kund (contracts/innehallsmodell.md, *omdome*, FR-039). Källa, datum och
// samtycke är obligatoriska.
import { defineField, defineType } from "sanity";
import { godkant, iFramtiden, langd } from "./falt/regler.ts";
import { sprakText } from "./falt/text.ts";

const KALLOR = ["google", "facebook", "mejl", "annan"];

function intePaFramtiden(datum: string | undefined): true | string {
  if (datum === undefined || !iFramtiden(datum)) return true;
  return "Datumet får inte vara i framtiden.";
}

export const omdome = defineType({
  name: "omdome",
  title: "Omdöme",
  type: "document",
  fields: [
    sprakText({ name: "text", title: "Text", min: 1, max: 600 }),
    defineField({
      name: "namn",
      title: "Namn",
      description: 'Som kunden har godkänt, till exempel "Anna och Erik".',
      type: "string",
      validation: (regel) => regel.custom<string>(langd(1, 60)),
    }),
    defineField({
      name: "eventtyp",
      title: "Eventtyp",
      type: "reference",
      to: [{ type: "eventtyp" }],
      validation: (regel) => regel.required(),
    }),
    defineField({
      name: "datum",
      title: "Datum",
      type: "date",
      validation: (regel) => [regel.required(), regel.custom<string>(intePaFramtiden)],
    }),
    defineField({
      name: "kalla",
      title: "Källa",
      type: "string",
      options: { list: KALLOR },
      validation: (regel) => regel.required(),
    }),
    defineField({ name: "lank", title: "Länk", type: "url" }),
    defineField({
      name: "samtycke",
      title: "Kunden har godkänt att omdömet visas",
      type: "boolean",
      validation: (regel) => regel.custom<boolean>(godkant),
    }),
    defineField({
      name: "omrade",
      title: "Område",
      type: "reference",
      to: [{ type: "omrade" }],
    }),
  ],
  preview: { select: { title: "namn", subtitle: "datum" } },
});
