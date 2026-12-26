// Dokumenten med fasta id och de enskilda dokumenten (contracts/innehallsmodell.md). De kan inte
// skapas eller tas bort i Studio, bara redigeras. Id:n är desamma som i bygget och i
// prisreglerna, och adresserna styrs av koden.

export interface FastDokument {
  id: string;
  titel: string;
}

export const SIDOR: readonly FastDokument[] = [
  { id: "start", titel: "Start" },
  { id: "pris-och-boka", titel: "Pris och boka" },
  { id: "utrustning", titel: "Utrustning" },
  { id: "om-oss", titel: "Om oss" },
  { id: "vanliga-fragor", titel: "Vanliga frågor" },
  { id: "kontakt", titel: "Kontakt" },
  { id: "integritet", titel: "Integritet" },
];

export const EVENTTYPER: readonly FastDokument[] = [
  { id: "brollop", titel: "Bröllop" },
  { id: "foretagsfest", titel: "Företagsfest" },
  { id: "fodelsedag", titel: "Födelsedag" },
  { id: "student", titel: "Student" },
  { id: "klubb", titel: "Klubb" },
  { id: "privatfest", titel: "Privatfest" },
];

export const OMRADEN: readonly FastDokument[] = [
  { id: "linkoping-och-ostergotland", titel: "Linköping och Östergötland" },
  { id: "goteborgsregionen", titel: "Göteborgsregionen" },
];

// De enskilda dokumenten har typens namn som id.
export const ENSKILDA: readonly FastDokument[] = [
  { id: "installningar", titel: "Inställningar" },
  { id: "bokningsvillkor", titel: "Bokningsvillkor" },
  { id: "fakta", titel: "Fakta" },
];

// Typerna vars dokument inte kan skapas eller tas bort i Studio.
export const TYPER_MED_FASTA_ID: ReadonlySet<string> = new Set([
  "sida",
  "eventtyp",
  "omrade",
  ...ENSKILDA.map((dokument) => dokument.id),
]);
