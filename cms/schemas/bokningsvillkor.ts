// Bokningsvillkoren, ett enda dokument (contracts/innehallsmodell.md, *bokningsvillkor*, FR-048).
import { defineField, defineType } from "sanity";
import { sprakRikText } from "./falt/rikText.ts";

export const bokningsvillkor = defineType({
  name: "bokningsvillkor",
  title: "Bokningsvillkor",
  type: "document",
  fields: [
    sprakRikText({ name: "text", title: "Text", obligatorisk: true }),
    defineField({
      name: "galler_fran",
      title: "Gäller från",
      type: "date",
      validation: (regel) => regel.required(),
    }),
  ],
});
