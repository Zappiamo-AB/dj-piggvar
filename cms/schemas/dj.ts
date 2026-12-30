// En DJ (contracts/innehallsmodell.md, *dj*, FR-034, FR-035). Fält för pris, tillgänglighet
// eller bokning av en enskild DJ finns inte.
import { defineArrayMember, defineField, defineType } from "sanity";
import { langd } from "./falt/regler.ts";
import { sprakRikText } from "./falt/rikText.ts";
import { sprakText } from "./falt/text.ts";
import { arUniktDjnamn } from "./falt/unikt.ts";
import { mix } from "./mix.ts";
import { oforandradEfterPublicering, slugensTecken } from "./slug.ts";

const FORSTA_ARET = 1970;

// DJ-sidans titel är "<namn> | DJ Piggvar" och får ha högst 60 tecken (contracts/sajt.md, T412).
const NAMNETS_LANGD = 47;

function arRimligtArtal(ar: number, iar: number): boolean {
  return Number.isInteger(ar) && ar >= FORSTA_ARET && ar <= iar;
}

function spelarSedan(ar: number | undefined): true | string {
  const iar = new Date().getFullYear();
  if (ar === undefined || arRimligtArtal(ar, iar)) return true;
  return `Ett årtal mellan ${FORSTA_ARET} och ${iar}.`;
}

const namnet = defineField({
  name: "namn",
  title: "Namn",
  type: "string",
  validation: (regel) => [
    regel.custom<string>(langd(1, NAMNETS_LANGD)),
    regel.custom<string>(arUniktDjnamn),
  ],
});

export const dj = defineType({
  name: "dj",
  title: "DJ",
  type: "document",
  fields: [
    namnet,
    defineField({
      name: "slug",
      title: "Slug",
      description: "Adressen till DJ-sidan, /dj/<slug>/.",
      type: "slug",
      options: { source: "namn" },
      validation: (regel) => [
        regel.required().custom(slugensTecken),
        regel.custom(oforandradEfterPublicering).warning(),
      ],
    }),
    defineField({ name: "foto", title: "Foto", type: "bild" }),
    sprakText({ name: "kort_presentation", title: "Kort presentation", min: 1, max: 155 }),
    sprakRikText({ name: "presentation", title: "Presentation", obligatorisk: true }),
    defineField({
      name: "eventtyper",
      title: "Eventtyper",
      type: "array",
      of: [defineArrayMember({ type: "reference", to: [{ type: "eventtyp" }] })],
    }),
    defineField({
      name: "genrer",
      title: "Genrer",
      type: "array",
      of: [defineArrayMember({ type: "string", validation: (regel) => regel.max(30) })],
      validation: (regel) => regel.max(10),
    }),
    defineField({
      name: "spelar_sedan",
      title: "Spelar sedan",
      description: 'Visas som "DJ sedan 2009".',
      type: "number",
      validation: (regel) => regel.custom<number>(spelarSedan),
    }),
    defineField({
      name: "sociala_lankar",
      title: "Sociala länkar",
      type: "array",
      of: [defineArrayMember({ type: "social_lank" })],
    }),
    defineField({
      name: "mixar",
      title: "Mixar",
      type: "array",
      of: [mix],
      validation: (regel) => regel.max(6),
    }),
    defineField({
      name: "ordning",
      title: "Ordning",
      type: "number",
      validation: (regel) => regel.required(),
    }),
  ],
  preview: { select: { title: "namn", subtitle: "slug.current", media: "foto" } },
});
