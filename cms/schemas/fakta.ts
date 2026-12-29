// Faktan, ett enda dokument med verifierbara uppgifter om verksamheten
// (contracts/innehallsmodell.md, *fakta*, FR-051).
import { defineArrayMember, defineField, defineType } from "sanity";
import { logotypensRegler } from "./falt/bild.ts";
import { godkant } from "./falt/regler.ts";
import { sprakText } from "./falt/text.ts";

const BARA_VERKLIGA = "Ange bara verkliga uppgifter";

const siffra = defineArrayMember({
  name: "siffra",
  title: "Siffra",
  type: "object",
  fields: [
    defineField({
      name: "varde",
      title: "Värde",
      type: "string",
      validation: (regel) => regel.required(),
    }),
    sprakText({ name: "etikett", title: "Etikett", min: 1, max: 100 }),
  ],
  preview: { select: { title: "varde", subtitle: "etikett.sv" } },
});

const kund = defineArrayMember({
  name: "kund",
  title: "Kund",
  type: "object",
  fields: [
    defineField({
      name: "namn",
      title: "Namn",
      type: "string",
      validation: (regel) => regel.required(),
    }),
    defineField({
      name: "logotyp",
      title: "Logotyp",
      description:
        "PNG eller WebP med genomskinlig bakgrund, minst 96 px hög. Be kunden om en version för mörk bakgrund, eftersom sajten är mörk.",
      type: "bild",
      validation: logotypensRegler,
    }),
    defineField({
      name: "tillstand",
      title: "Kunden har godkänt att logotypen visas",
      type: "boolean",
      validation: (regel) => regel.custom<boolean>(godkant),
    }),
  ],
  preview: { select: { title: "namn", media: "logotyp" } },
});

export const fakta = defineType({
  name: "fakta",
  title: "Fakta",
  type: "document",
  fields: [
    defineField({
      name: "siffror",
      title: "Siffror",
      description: BARA_VERKLIGA,
      type: "array",
      of: [siffra],
      validation: (regel) => regel.max(4),
    }),
    defineField({
      name: "kunder",
      title: "Kunder",
      description: BARA_VERKLIGA,
      type: "array",
      of: [kund],
    }),
  ],
  preview: { prepare: () => ({ title: "Fakta" }) },
});
