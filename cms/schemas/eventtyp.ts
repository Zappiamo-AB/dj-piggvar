// En eventtyp, med samma id som i prisreglerna (contracts/innehallsmodell.md, *eventtyp*).
import { defineType } from "sanity";
import { sprakText } from "./falt/text.ts";
import { sidansFalt } from "./sidfalt.ts";

export const eventtyp = defineType({
  name: "eventtyp",
  title: "Eventtyp",
  type: "document",
  fields: [
    ...sidansFalt,
    sprakText({
      name: "kort_text",
      title: "Kort text",
      description: "Används i listor och i llms.txt.",
      max: 160,
    }),
  ],
  preview: { select: { title: "rubrik.sv", subtitle: "_id" } },
});
