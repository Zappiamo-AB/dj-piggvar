// Inställningarna för Sanitys kommandorad i cms/ (`sanity dev`, `sanity build`,
// `sanity deploy`), med samma projekt som Studio (sanity.config.ts).
//
// SANITY_STUDIO_APP_ID är id:t för den driftsatta Studion, så att `sanity deploy` träffar rätt
// Studio för test och produktion utan att fråga (T410). Utan variabeln frågar kommandot.
import { defineCliConfig } from "sanity/cli";

const appId = process.env.SANITY_STUDIO_APP_ID;

export default defineCliConfig({
  api: {
    projectId: process.env.SANITY_STUDIO_PROJEKT_ID ?? "",
    dataset: "production",
  },
  ...(appId ? { deployment: { appId } } : {}),
});
