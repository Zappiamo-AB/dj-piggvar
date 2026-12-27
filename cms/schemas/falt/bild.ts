// Bilden: en Sanity-bild med alternativtext `{sv, en}` (contracts/innehallsmodell.md, *Bild*).
// Svensk alternativtext är obligatorisk (FR-030). En bild smalare än 1 200 px ger en varning.
import { type Image, defineField, defineType } from "sanity";
import { type Svar, langd } from "./regler.ts";

const MINSTA_BREDD = 1200;

// Bildens bredd ur tillgångens id, `image-<hash>-<bredd>x<höjd>-<format>`.
export function bredd(bild: Image | undefined): number | undefined {
  const traff = /-(\d+)x\d+-[a-z]+$/.exec(bild?.asset?._ref ?? "");
  return traff?.[1] === undefined ? undefined : Number(traff[1]);
}

function tillrackligtBred(bild: Image | undefined): Svar {
  const pixlar = bredd(bild);
  if (pixlar === undefined || pixlar >= MINSTA_BREDD) return true;
  return `Bilden är ${pixlar} px bred. Använd en bild som är minst ${MINSTA_BREDD} px bred.`;
}

// En typ, inte ett gränssnitt, eftersom Sanitys regler kräver en typ med indexsignatur.
type Alternativtext = { sv?: string; en?: string };

// Samma gränser och samma form för platshållare som bygget (src/djpiggvar/innehall/doman/modeller.py).
const ALTERNATIVTEXT = { min: 10, max: 160 };
const PLATSHALLARE = /\{[a-z_]+:[^{}]*\}/;

function svenskAlternativtext(alt: Alternativtext | undefined): Svar {
  const sv = alt?.sv ?? "";
  if (sv.trim() === "") return "Svensk alternativtext krävs (FR-030).";
  if (PLATSHALLARE.test(sv)) return "Platshållare får inte stå i alternativtexten.";
  return langd(ALTERNATIVTEXT.min, ALTERNATIVTEXT.max)(sv);
}

export const bild = defineType({
  name: "bild",
  title: "Bild",
  type: "image",
  options: { hotspot: true },
  fields: [
    defineField({
      name: "alt",
      title: "Alternativtext",
      description: "Beskriv vad bilden visar för den som inte ser den.",
      type: "object",
      fields: [
        defineField({ name: "sv", title: "Svenska", type: "string" }),
        defineField({ name: "en", title: "Engelska", type: "string" }),
      ],
      validation: (regel) => regel.custom<Alternativtext>(svenskAlternativtext),
    }),
  ],
  validation: (regel) => regel.custom<Image>(tillrackligtBred).warning(),
});
