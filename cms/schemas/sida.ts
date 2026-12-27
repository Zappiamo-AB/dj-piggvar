// En fast sida (contracts/innehallsmodell.md, *sida*). Id:t är fast, och sidan kan bara
// redigeras i Studio (cms/struktur.ts).
import { defineType } from "sanity";
import { sidansFalt } from "./sidfalt.ts";

export const sida = defineType({
  name: "sida",
  title: "Sida",
  type: "document",
  fields: sidansFalt,
  preview: { select: { title: "rubrik.sv", subtitle: "_id" } },
});
