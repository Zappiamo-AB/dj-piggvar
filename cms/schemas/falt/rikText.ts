// Begränsad rik text per språk, `{sv: [block], en: [block]}` (contracts/innehallsmodell.md,
// *Begränsad rik text*): stycken, fetstil, länkar och punktlistor. Inga rubriker och inga
// inbäddningar.
import { type PortableTextBlock, defineArrayMember, defineField } from "sanity";
import { type Svar, utanBelopp } from "./regler.ts";

// Länkarna i texten, med samma regel som bygget (src/djpiggvar/webbplats/tillampning/rik_text.py):
// till sajten (`/`, men inte `//värd`), till `https://` och till `mailto:`. Ett omvänt
// snedstreck, blanksteg eller styrtecken stoppas, eftersom en webbläsare kan läsa adressen som
// en annan värd.
const TILLATNA_LANKAR = ["/", "https://", "mailto:"];
const ANNAN_VARD = "//";
const TECKEN_SOM_WEBBLASAREN_TOLKAR = /[\\\s\p{C}]/u;

function tillatenLank(adress: string | undefined): Svar {
  const mal = adress ?? "";
  const tillaten =
    !mal.startsWith(ANNAN_VARD) &&
    !TECKEN_SOM_WEBBLASAREN_TOLKAR.test(mal) &&
    TILLATNA_LANKAR.some((borjan) => mal.startsWith(borjan));
  return tillaten ? true : "Länken får bara gå till sajten (/…), till https:// eller till mailto:.";
}

const block = defineArrayMember({
  type: "block",
  styles: [{ title: "Stycke", value: "normal" }],
  lists: [{ title: "Punktlista", value: "bullet" }],
  marks: {
    decorators: [{ title: "Fetstil", value: "strong" }],
    annotations: [
      {
        name: "link",
        title: "Länk",
        type: "object",
        fields: [
          defineField({
            name: "href",
            title: "Adress",
            type: "url",
            validation: (regel) =>
              regel
                .required()
                .uri({ scheme: ["https", "mailto"], allowRelative: true })
                .custom<string>(tillatenLank),
          }),
        ],
      },
    ],
  },
});

// Texten i alla spann i blocken, för varningen om belopp.
export function blockensText(blocken: PortableTextBlock[] | undefined): string {
  const spann = (blocken ?? []).flatMap((b) => (Array.isArray(b.children) ? b.children : []));
  return spann.map((s) => (typeof s.text === "string" ? s.text : "")).join(" ");
}

function harText(blocken: PortableTextBlock[] | undefined): boolean {
  return blockensText(blocken).trim() !== "";
}

export interface RikTextfalt {
  name: string;
  title: string;
  obligatorisk: boolean;
  description?: string;
}

function svenskRikText(obligatorisk: boolean) {
  return defineField({
    name: "sv",
    title: "Svenska",
    type: "array",
    of: [block],
    validation: (regel) => [
      regel.custom<PortableTextBlock[]>((blocken) =>
        obligatorisk && !harText(blocken) ? "Obligatoriskt." : true,
      ),
      regel.custom<PortableTextBlock[]>((blocken) => utanBelopp(blockensText(blocken))).warning(),
    ],
  });
}

export function sprakRikText(falt: RikTextfalt) {
  return defineField({
    name: falt.name,
    title: falt.title,
    type: "object",
    ...(falt.description === undefined ? {} : { description: falt.description }),
    fields: [
      svenskRikText(falt.obligatorisk),
      defineField({ name: "en", title: "Engelska", type: "array", of: [block] }),
    ],
    validation: (regel) => (falt.obligatorisk ? regel.required() : regel),
  });
}
