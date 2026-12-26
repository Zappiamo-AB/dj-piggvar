// Texten och fotot för ett tillval i prisreglerna, eller för grundpaketet
// (contracts/innehallsmodell.md, *tillval_text*, FR-050). Priset skrivs aldrig som belopp här.
import { defineField, defineType } from "sanity";
import { sprakText } from "./falt/text.ts";
import { arUnikt } from "./falt/unikt.ts";

export const tillvalText = defineType({
  name: "tillval_text",
  title: "Tillvalstext",
  type: "document",
  fields: [
    defineField({
      name: "tillval_id",
      title: "Tillvalets id",
      description: "Id:t i prisreglerna, till exempel toppar. Grundpaketet har id:t grundpaket.",
      type: "string",
      validation: (regel) => [
        regel.required().regex(/^[a-z_]+$/, { name: "id med gemener och understreck" }),
        regel.custom<string>(arUnikt("tillval_id")),
      ],
    }),
    sprakText({ name: "beskrivning", title: "Beskrivning", min: 1, max: 300 }),
    defineField({ name: "foto", title: "Foto", type: "bild" }),
  ],
  preview: { select: { title: "tillval_id", subtitle: "beskrivning.sv" } },
});
