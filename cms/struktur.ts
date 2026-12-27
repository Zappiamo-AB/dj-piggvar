// Studios struktur (T109): sidor, eventtyper och områden har fasta id och listas ett och ett,
// och Inställningar, Bokningsvillkor och Fakta är enskilda dokument. Resten av typerna listas
// som vanligt, och där går det att skapa nya dokument.
import type { ListItemBuilder, StructureBuilder, StructureResolver } from "sanity/structure";
import {
  ENSKILDA,
  EVENTTYPER,
  type FastDokument,
  OMRADEN,
  SIDOR,
  TYPER_MED_FASTA_ID,
} from "./fastaId.ts";

function fastDokument(S: StructureBuilder, typ: string, dokument: FastDokument): ListItemBuilder {
  return S.listItem()
    .id(dokument.id)
    .title(dokument.titel)
    .child(S.document().schemaType(typ).documentId(dokument.id).title(dokument.titel));
}

function fastaDokument(
  S: StructureBuilder,
  typ: string,
  titel: string,
  dokumenten: readonly FastDokument[],
): ListItemBuilder {
  const poster = dokumenten.map((dokument) => fastDokument(S, typ, dokument));
  return S.listItem().id(typ).title(titel).child(S.list().id(typ).title(titel).items(poster));
}

export const struktur: StructureResolver = (S) => {
  const enskilda = ENSKILDA.map((dokument) => fastDokument(S, dokument.id, dokument));
  const ovriga = S.documentTypeListItems().filter(
    (post) => !TYPER_MED_FASTA_ID.has(post.getId() ?? ""),
  );
  return S.list()
    .title("Innehåll")
    .items([
      fastaDokument(S, "sida", "Sidor", SIDOR),
      fastaDokument(S, "eventtyp", "Eventtyper", EVENTTYPER),
      fastaDokument(S, "omrade", "Områden", OMRADEN),
      S.divider(),
      ...ovriga,
      S.divider(),
      ...enskilda,
    ]);
};
