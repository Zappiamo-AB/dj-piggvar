// Språkfältet: text som visas på sajten, som ett objekt `{sv, en}` (contracts/innehallsmodell.md,
// *Språkfält*). Svenska är obligatoriskt när fältet är det, engelska är valfritt.
import { defineField } from "sanity";
import { langd, utanBelopp } from "./regler.ts";

export interface Textfalt {
  name: string;
  title: string;
  max: number;
  min?: number;
  description?: string;
}

// Längre texter får en textruta med flera rader.
function textTyp(falt: Textfalt): "string" | "text" {
  return falt.max > 160 ? "text" : "string";
}

// Ett språkfält med längdgränser för den svenska texten. `min` saknas för ett valfritt fält.
export function sprakText(falt: Textfalt) {
  const min = falt.min ?? 0;
  const typ = textTyp(falt);
  return defineField({
    name: falt.name,
    title: falt.title,
    type: "object",
    ...(falt.description === undefined ? {} : { description: falt.description }),
    fields: [
      defineField({
        name: "sv",
        title: "Svenska",
        type: typ,
        validation: (regel) => [
          regel.custom<string>(langd(min, falt.max)),
          regel.custom<string>((text) => utanBelopp(text ?? "")).warning(),
        ],
      }),
      defineField({
        name: "en",
        title: "Engelska",
        type: typ,
        validation: (regel) => regel.custom<string>(langd(0, falt.max)),
      }),
    ],
    validation: (regel) => (min > 0 ? regel.required() : regel),
  });
}
