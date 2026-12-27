import { bokningsvillkor } from "./bokningsvillkor.ts";
import { dj } from "./dj.ts";
import { eventtyp } from "./eventtyp.ts";
import { fakta } from "./fakta.ts";
// Alla typer i innehållsmodellen (contracts/innehallsmodell.md), som Studio och kommandot
// validera använder.
import { bild } from "./falt/bild.ts";
import { socialLank } from "./falt/socialLank.ts";
import { fraga } from "./fraga.ts";
import { installningar } from "./installningar.ts";
import { omdome } from "./omdome.ts";
import { omrade } from "./omrade.ts";
import { sida } from "./sida.ts";
import { sektion } from "./sidfalt.ts";
import { tillvalText } from "./tillvalText.ts";

export const schemaTyper = [
  bild,
  socialLank,
  sektion,
  sida,
  eventtyp,
  omrade,
  fraga,
  tillvalText,
  bokningsvillkor,
  fakta,
  installningar,
  dj,
  omdome,
];
