// Ett område, kopplat i koden till en zon i prisreglerna (contracts/innehallsmodell.md,
// *omrade*, FR-046).
import { defineType } from "sanity";
import { sprakRikText } from "./falt/rikText.ts";
import { sidansFalt } from "./sidfalt.ts";

export const omrade = defineType({
  name: "omrade",
  title: "Område",
  type: "document",
  fields: [
    ...sidansFalt,
    sprakRikText({
      name: "lokalt",
      title: "Lokalt",
      description: "Till exempel lokaler där DJ Piggvar har spelat.",
      obligatorisk: false,
    }),
  ],
  preview: { select: { title: "rubrik.sv", subtitle: "_id" } },
});
