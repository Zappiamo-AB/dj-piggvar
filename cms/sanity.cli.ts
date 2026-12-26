// Inställningarna för Sanitys kommandorad i cms/ (`sanity dev`, `sanity build`,
// `sanity deploy`), med samma projekt som Studio (sanity.config.ts).
import { defineCliConfig } from "sanity/cli";

export default defineCliConfig({
  api: {
    projectId: process.env.SANITY_STUDIO_PROJEKT_ID ?? "",
    dataset: "production",
  },
});
