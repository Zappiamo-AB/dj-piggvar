// Prövar dokument i en ndjson-fil mot Studios regler i cms/schemas/, utan inloggning och utan
// nätet (T155, research R31):
//
//     npm --prefix cms run --silent validera -- <fil.ndjson>
//
// Skriver en rad per dokument med markeringar, i samma form som
// `sanity documents validate --format ndjson`, och avslutas med status 1 när något dokument har
// ett fel. `sanity documents validate` kräver en inloggning även med `--file`, och därför
// används Sanitys egen validering (`@sanity/validation`) direkt.
//
// Referenser finns när dokumentet de pekar på står i filen. Bilder och filer finns alltid,
// eftersom de ligger i datasetet och aldrig i filen. Frågor mot datasetet, som om en
// slug redan används, svarar att inget annat dokument krockar, eftersom filen prövas för sig.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  type DocumentValidationMarker,
  type ValidationClient,
  validateDocument,
} from "@sanity/validation";
import { type SanityDocument, createSchema } from "sanity";
import { schemaTyper } from "./schemas/index.ts";

interface Resultat {
  documentId: string;
  documentType: string;
  level: "error" | "warning" | "info";
  markers: DocumentValidationMarker[];
}

const schema = createSchema({ name: "validera", types: schemaTyper });

// Svaret från ett dataset utan andra dokument. En fråga med formen `!defined(...)` frågar om
// värdet är ledigt, och det är det alltid. Andra frågor hämtar en lista ur de andra dokumenten,
// som DJ:arnas namn, och den är tom.
async function svaretUtanAndraDokument(fraga: string): Promise<true | []> {
  return fraga.startsWith("!defined(") ? true : [];
}

// En klient som aldrig går mot nätet.
const klientUtanNatet = {
  fetch: svaretUtanAndraDokument,
  getDataUrl: (operation: string) => `/data/${operation}`,
  request: async () => ({}),
  observable: { fetch: svaretUtanAndraDokument },
  withConfig: () => klientUtanNatet,
} as unknown as ValidationClient;

// En relativ sökväg gäller katalogen där npm startades (INIT_CWD), inte cms/.
function lasDokumenten(fil: string): SanityDocument[] {
  const sokvag = resolve(process.env.INIT_CWD ?? process.cwd(), fil);
  const rader = readFileSync(sokvag, "utf-8").split("\n");
  return rader.filter((rad) => rad.trim() !== "").map((rad) => JSON.parse(rad) as SanityDocument);
}

// Bilder och filer har id:n som `image-<hash>-<bredd>x<höjd>-<format>`.
function arTillgang(id: string): boolean {
  return id.startsWith("image-") || id.startsWith("file-");
}

function nivan(markeringar: DocumentValidationMarker[]): Resultat["level"] {
  if (markeringar.some((m) => m.level === "error")) return "error";
  if (markeringar.some((m) => m.level === "warning")) return "warning";
  return "info";
}

async function provaDokumentet(dokument: SanityDocument, idn: Set<string>): Promise<Resultat> {
  const { markers } = await validateDocument({
    document: dokument,
    schema,
    client: klientUtanNatet,
    getDocumentExists: async ({ id }) => idn.has(id) || arTillgang(id),
    validateReferenceTypes: false,
  });
  return { documentId: dokument._id, documentType: dokument._type, level: nivan(markers), markers };
}

async function main(fil: string | undefined): Promise<number> {
  if (fil === undefined) {
    console.error("Användning: npm --prefix cms run --silent validera -- <fil.ndjson>");
    return 2;
  }
  const dokumenten = lasDokumenten(fil);
  const idn = new Set(dokumenten.map((dokument) => dokument._id));
  const resultaten = await Promise.all(dokumenten.map((d) => provaDokumentet(d, idn)));
  const medMarkeringar = resultaten.filter((resultat) => resultat.markers.length > 0);
  for (const resultat of medMarkeringar) console.log(JSON.stringify(resultat));
  return medMarkeringar.some((resultat) => resultat.level === "error") ? 1 : 0;
}

process.exitCode = await main(process.argv[2]);
