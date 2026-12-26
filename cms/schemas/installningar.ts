// Inställningarna, ett enda dokument med verksamhetens sociala länkar (contracts/innehallsmodell.md,
// *installningar*, FR-036). Företagsuppgifterna ligger i config/foretag.toml.
import { defineArrayMember, defineField, defineType } from "sanity";

export const installningar = defineType({
  name: "installningar",
  title: "Inställningar",
  type: "document",
  fields: [
    defineField({
      name: "sociala_lankar",
      title: "Sociala länkar",
      type: "array",
      of: [defineArrayMember({ type: "social_lank" })],
    }),
  ],
  preview: { prepare: () => ({ title: "Inställningar" }) },
});
