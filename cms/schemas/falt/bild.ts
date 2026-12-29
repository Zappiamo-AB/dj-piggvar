// Bilden: en Sanity-bild med alternativtext `{sv, en}` (contracts/innehallsmodell.md, *Bild*).
// Svensk alternativtext är obligatorisk (FR-030). En bild smalare än 1 200 px ger en varning.
// SVG går inte att använda i något bildfält. Kundernas logotyper har egna regler: PNG eller WebP,
// och en varning under 96 px höjd (T388, research R20).
import { type Image, type Rule, defineField, defineType } from "sanity";
import { type Svar, langd } from "./regler.ts";

const MINSTA_BREDD = 1200;
const LOGOTYPENS_MINSTA_HOJD = 96;
const LOGOTYPENS_FORMAT = ["png", "webp"];

type Bildfil = { bredd: number; hojd: number; format: string };

// Bildfilens storlek och format ur tillgångens id, `image-<hash>-<bredd>x<höjd>-<format>`.
function bildfilen(bild: Image | undefined): Bildfil | undefined {
  const traff = /-(\d+)x(\d+)-([a-z]+)$/.exec(bild?.asset?._ref ?? "");
  if (traff === null) return undefined;
  const [, bredd, hojd, format = ""] = traff;
  return { bredd: Number(bredd), hojd: Number(hojd), format };
}

function inteSvg(bild: Image | undefined): Svar {
  if (bildfilen(bild)?.format !== "svg") return true;
  return "SVG går inte att använda. Använd JPEG, PNG eller WebP.";
}

function tillrackligtBred(bild: Image | undefined): Svar {
  const fil = bildfilen(bild);
  if (fil === undefined || fil.bredd >= MINSTA_BREDD) return true;
  return `Bilden är ${fil.bredd} px bred. Använd en bild som är minst ${MINSTA_BREDD} px bred.`;
}

function logotypensFormat(bild: Image | undefined): Svar {
  const fil = bildfilen(bild);
  if (fil === undefined || LOGOTYPENS_FORMAT.includes(fil.format)) return true;
  return "Logotypen ska vara PNG eller WebP, så att genomskinligheten finns kvar.";
}

function tillrackligtHog(bild: Image | undefined): Svar {
  const fil = bildfilen(bild);
  if (fil === undefined || fil.hojd >= LOGOTYPENS_MINSTA_HOJD) return true;
  return `Logotypen är ${fil.hojd} px hög. Använd en som är minst ${LOGOTYPENS_MINSTA_HOJD} px hög.`;
}

// Reglerna för en kunds logotyp. Ett fälts egna regler ersätter bildtypens regler, så varningen
// vid 1 200 px gäller inte logotyper.
export function logotypensRegler(regel: Rule): Rule[] {
  return [
    regel.required().custom<Image>(logotypensFormat),
    regel.custom<Image>(tillrackligtHog).warning(),
  ];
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
  validation: (regel) => [
    regel.custom<Image>(inteSvg),
    regel.custom<Image>(tillrackligtBred).warning(),
  ],
});
