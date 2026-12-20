// Räknar om V8:s täckning från e2e i Chromium till frontend/src/*.ts i Istanbuls format
// (T288, research R43 punkt 3). Körs av tests/e2e/typescript_tackning.py efter e2e-testerna:
//
//   node scripts/v8_till_istanbul.mjs <v8-data.json> <e2e-typescript.json>
//
// Indatan är en lista med en post per test och skript: {"fil": <JavaScript-filen på disken>,
// "funktioner": <V8:s funktioner för skriptet>}. v8-to-istanbul följer filens source map till
// TypeScript-filen. Resultatet från varje post slås ihop per TypeScript-fil: satserna (en per
// rad) har samma nummer i varje post, medan funktionerna och grenarna beror på vad V8 såg och
// därför slås ihop efter sin plats i filen. Skriptet anropar inga andra värdar.

import { readFile, writeFile } from "node:fs/promises";
import V8ToIstanbul from "v8-to-istanbul";

async function somIstanbul(post) {
  const omraknare = new V8ToIstanbul(post.fil);
  await omraknare.load();
  omraknare.applyCoverage(post.funktioner);
  return omraknare.toIstanbul();
}

function nyckelFor(plats) {
  return JSON.stringify(plats);
}

function summeraGrenar(forsta, andra) {
  return forsta.map((antal, index) => antal + (andra[index] ?? 0));
}

// Funktionerna och grenarna: kartan med platserna och antalen per nummer.
const FUNKTIONERNA = { karta: "fnMap", antal: "f", summera: (forsta, andra) => forsta + andra };
const GRENARNA = { karta: "branchMap", antal: "b", summera: summeraGrenar };

function slaIhopEfterPlats(samlad, ny, { karta, antal, summera }) {
  const efterPlats = new Map(
    Object.entries(samlad[karta]).map(([nummer, plats]) => [nyckelFor(plats), nummer]),
  );
  for (const [nummer, plats] of Object.entries(ny[karta])) {
    const befintligt = efterPlats.get(nyckelFor(plats));
    if (befintligt === undefined) {
      const nytt = String(Object.keys(samlad[karta]).length);
      efterPlats.set(nyckelFor(plats), nytt);
      samlad[karta][nytt] = plats;
      samlad[antal][nytt] = ny[antal][nummer];
    } else {
      samlad[antal][befintligt] = summera(samlad[antal][befintligt], ny[antal][nummer]);
    }
  }
}

function slaIhopFilen(samlad, ny) {
  for (const nummer of Object.keys(ny.s)) {
    samlad.s[nummer] = (samlad.s[nummer] ?? 0) + ny.s[nummer];
  }
  slaIhopEfterPlats(samlad, ny, FUNKTIONERNA);
  slaIhopEfterPlats(samlad, ny, GRENARNA);
}

async function main() {
  const [indata, utdata] = process.argv.slice(2);
  const posterna = JSON.parse(await readFile(indata, "utf8"));
  const samlad = {};
  for (const post of posterna) {
    for (const [fil, tackning] of Object.entries(await somIstanbul(post))) {
      if (samlad[fil] === undefined) {
        samlad[fil] = tackning;
      } else {
        slaIhopFilen(samlad[fil], tackning);
      }
    }
  }
  await writeFile(utdata, `${JSON.stringify(samlad, null, 2)}\n`, "utf8");
}

await main();
