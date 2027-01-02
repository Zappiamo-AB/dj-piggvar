// Sanity Studio för DJ Piggvar (T105, research R18). Projektet anges med miljövariabeln
// SANITY_STUDIO_PROJEKT_ID, så att samma Studio fungerar mot produktionen och mot testprojektet
// (research R31).
import { type DocumentActionComponent, defineConfig } from "sanity";
import { structureTool } from "sanity/structure";
import { TYPER_MED_FASTA_ID } from "./fastaId.ts";
import { utseende } from "./miljo.ts";
import { schemaTyper } from "./schemas/index.ts";
import { struktur } from "./struktur.ts";

const PROJEKT_ID = process.env.SANITY_STUDIO_PROJEKT_ID ?? "";

// Dokumenten med fasta id kan inte skapas, dupliceras eller tas bort (T109).
const BORTTAGNA_HANDLINGAR = new Set(["delete", "duplicate", "unpublish"]);

function tillatnaHandlingar(
  handlingar: DocumentActionComponent[],
  typ: string,
): DocumentActionComponent[] {
  if (!TYPER_MED_FASTA_ID.has(typ)) return handlingar;
  return handlingar.filter((handling) => !BORTTAGNA_HANDLINGAR.has(handling.action ?? ""));
}

export default defineConfig({
  name: "djpiggvar",
  ...utseende(PROJEKT_ID),
  projectId: PROJEKT_ID,
  dataset: "production",
  plugins: [structureTool({ structure: struktur })],
  schema: {
    types: schemaTyper,
    templates: (mallar) => mallar.filter((mall) => !TYPER_MED_FASTA_ID.has(mall.schemaType)),
  },
  document: {
    actions: (handlingar, sammanhang) => tillatnaHandlingar(handlingar, sammanhang.schemaType),
    newDocumentOptions: (forslag) =>
      forslag.filter((mall) => !TYPER_MED_FASTA_ID.has(mall.templateId)),
  },
});
