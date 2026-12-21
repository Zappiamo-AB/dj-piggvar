// Bokningsförfrågan i samma formulär som kalkylatorn (FR-012, T072, research R38).
// Utan skriptet visas alla steg på en sida och servern gör allt. Med skriptet visas ett steg i
// taget, fälten valideras när besökaren lämnar dem och vid Fortsätt, och förfrågan skickas som
// JSON. Skriptet har inga egna regler och inga egna texter: reglerna är HTML-attribut som
// mallen skriver ut från serverns regler, och texterna ligger vid fälten (data-fel-text).

import { harFaltfel, rensaFaltfel, visaFaltfel } from "./falt.js";

// Märker felen som det här skriptet visar. Kalkylatorns fel (postnummer, datum) har en annan
// källa och står kvar tills kalkylatorn räknar om (US1-9, US1-10).
const KALLA = "forfragan";

type Pris = { summa_inkl_moms: number; prisversion: string };

type Svar = { status: number; kropp: Record<string, unknown> };

// En post i webbläsarens historik: vilket steg den visar och var i historiken den ligger.
// Platsen räknas från formulärets första post, som har plats 0.
type Post = { steg: number; plats: number };

class Forfragan {
  private steg = 1;
  private pris: Pris | null = null;
  private skickar = false;
  private vantarPaSteg1 = false;
  private plats = 0;
  // Steget som varje plats i historiken visar, så att historikensSteg[plats] är det aktuella.
  private readonly historikensSteg: number[] = [1];
  private readonly stegen: HTMLElement[];

  constructor(private readonly formular: HTMLFormElement) {
    this.stegen = [...formular.querySelectorAll<HTMLElement>("[data-steg]")];
  }

  starta(): void {
    for (const knapp of this.formular.querySelectorAll<HTMLElement>("[data-bara-utan-js]")) {
      knapp.hidden = true; // priset räknas ut direkt med skriptet (FR-010, FR-055)
    }
    history.replaceState({ steg: 1, plats: 0 } satisfies Post, "");
    this.visaSteg(1, false);
    window.addEventListener("popstate", (handelse) => this.motPopstate(handelse));
    this.formular.addEventListener("pris", (handelse) => {
      this.pris = (handelse as CustomEvent<Pris | null>).detail;
      this.skrivPris();
    });
    this.kundtyp()?.addEventListener("change", () => this.markeraForetagsfalten());
    this.markeraForetagsfalten();
    this.formular.addEventListener("focusout", (handelse) => {
      if (handelse.target instanceof HTMLElement) this.kontrolleraFalt(handelse.target);
    });
    this.formular.addEventListener("submit", (handelse) => {
      handelse.preventDefault();
      void this.fortsattEllerSkicka();
    });
    this.knapp("[data-fortsatt]").addEventListener("click", () => void this.fortsattEllerSkicka());
    this.knapp("[data-tillbaka]").addEventListener("click", () => this.tillbaka());
    this.knapp("[data-dubblett-ja]").addEventListener("click", () => void this.skickaIgen());
    this.knapp("[data-dubblett-nej]").addEventListener("click", () => this.behallForsta());
  }

  private knapp(valjare: string): HTMLButtonElement {
    const knapp = this.formular.querySelector<HTMLButtonElement>(valjare);
    if (knapp === null) throw new Error(`Mallen saknar ${valjare}`);
    return knapp;
  }

  // --- Steg ------------------------------------------------------------------------------------

  // Varje steg läggs i webbläsarens historik, så att bakåt- och framåtknappen går mellan stegen
  // (US2-13). Fälten ligger kvar i formuläret, så de ifyllda värdena finns kvar. Knappen
  // Tillbaka gör samma sak som webbläsarens bakåtknapp när föregående post i historiken är
  // föregående steg. Varje post vet sin plats i historiken, så skriptet behöver inte gissa
  // riktningen från stegnumret (servern kan skicka besökaren till ett tidigare steg).
  private gaTillSteg(nummer: number, flytta = true): void {
    if (nummer !== this.steg) {
      this.plats += 1;
      this.historikensSteg.length = this.plats; // en ny post tar bort posterna framåt
      this.historikensSteg.push(nummer);
      history.pushState({ steg: nummer, plats: this.plats } satisfies Post, "");
    }
    this.visaSteg(nummer, flytta);
  }

  private tillbaka(): void {
    if (this.historikensSteg[this.plats - 1] === this.steg - 1) history.back();
    else this.gaTillSteg(this.steg - 1);
  }

  private motPopstate(handelse: PopStateEvent): void {
    const post = handelse.state as Partial<Post> | null;
    if (post?.steg === undefined || post.plats === undefined) return;
    if (this.vantarPaSteg1) {
      this.vantarPaSteg1 = false;
      history.replaceState({ kvitto: true }, ""); // posten för steg 1 blir kvittoläget
      return;
    }
    if (this.kvittoVisas()) return; // kvittot har inga steg att gå till
    this.plats = post.plats;
    this.visaSteg(post.steg, false);
  }

  private kvittoVisas(): boolean {
    return this.formular.querySelector<HTMLElement>("[data-kvitto]")?.hidden === false;
  }

  private visaSteg(nummer: number, flytta = true): void {
    this.steg = nummer;
    this.stegen.forEach((sektion, index) => {
      sektion.hidden = index + 1 !== nummer;
    });
    const punkter = this.formular.querySelectorAll<HTMLElement>("[data-stegindikator] li");
    punkter.forEach((punkt, index) => {
      const lage = index + 1 < nummer ? "done" : index + 1 === nummer ? "current" : "";
      if (lage === "") punkt.removeAttribute("data-state");
      else punkt.dataset.state = lage;
      if (lage === "current") punkt.setAttribute("aria-current", "step");
      else punkt.removeAttribute("aria-current");
    });
    this.knapp("[data-tillbaka]").hidden = nummer === 1;
    this.knapp("[data-fortsatt]").hidden = nummer === this.stegen.length;
    this.knapp("[data-skicka]").hidden = nummer !== this.stegen.length;
    if (flytta) this.stegen[nummer - 1]?.querySelector<HTMLElement>("h2")?.focus();
  }

  private async fortsattEllerSkicka(): Promise<void> {
    const fel = this.kontrolleraSteg(this.steg);
    if (Object.keys(fel).length > 0) return this.visaFel(fel);
    if (this.steg < this.stegen.length) return this.gaTillSteg(this.steg + 1);
    const allaFel = this.kontrolleraAlla();
    if (Object.keys(allaFel).length > 0) return this.visaFel(allaFel);
    await this.skicka(null);
  }

  // --- Validering utifrån attributen mallen skriver ut ------------------------------------------

  private kontroller(rot: ParentNode): HTMLInputElement[] {
    const alla = rot.querySelectorAll<HTMLInputElement>("[data-fel-text]");
    return [...alla].filter((kontroll) => !this.ignoreras(kontroll));
  }

  // Faktureringsfälten gäller bara företag, och hör till kraven först då (FR-045).
  private ignoreras(kontroll: HTMLElement): boolean {
    return kontroll.closest("[data-fakturering]") !== null && !this.arForetag();
  }

  private kundtyp(): HTMLSelectElement | null {
    return this.formular.querySelector<HTMLSelectElement>("[name=kundtyp]");
  }

  private arForetag(): boolean {
    return this.kundtyp()?.value === "foretag";
  }

  // Företagsfälten är obligatoriska, också för skärmläsaren, bara när Företag är valt (FR-012).
  private markeraForetagsfalten(): void {
    const foretag = this.arForetag();
    for (const falt of this.formular.querySelectorAll<HTMLInputElement>("[data-kravs-foretag]")) {
      falt.required = foretag;
    }
  }

  private arOgiltig(kontroll: HTMLInputElement): boolean {
    if (kontroll.type === "checkbox") return kontroll.required && !kontroll.checked;
    const harVarde = kontroll.value.trim() !== "";
    if (!harVarde) return kontroll.required;
    return !kontroll.validity.valid;
  }

  private felIn(kontroller: HTMLInputElement[]): Record<string, string> {
    const fel: Record<string, string> = {};
    for (const kontroll of kontroller) {
      if (kontroll.type !== "checkbox") kontroll.value = kontroll.value.trim(); // som servern
      if (this.arOgiltig(kontroll)) fel[kontroll.name] = kontroll.dataset.felText ?? "";
    }
    return fel;
  }

  private kontrolleraFalt(mal: HTMLElement): void {
    const kontroll = mal.closest<HTMLInputElement>("[data-fel-text]") ?? (mal as HTMLInputElement);
    if (!kontroll.matches?.("[data-fel-text]") || this.ignoreras(kontroll)) return;
    const fel = this.felIn([kontroll]);
    if (Object.keys(fel).length === 0 && !harFaltfel(this.formular, kontroll.name, KALLA)) return;
    this.rensaOchVisaFalt([kontroll.name], fel);
  }

  private kontrolleraSteg(nummer: number): Record<string, string> {
    const sektion = this.stegen[nummer - 1];
    const fel = this.felIn(sektion ? this.kontroller(sektion) : []);
    this.rensaOchVisa(fel, sektion);
    return fel;
  }

  private kontrolleraAlla(): Record<string, string> {
    const fel = this.felIn(this.kontroller(this.formular));
    this.rensaOchVisa(fel, this.formular);
    return fel;
  }

  private rensaOchVisa(fel: Record<string, string>, rot: ParentNode | undefined): void {
    const namn = rot ? this.kontroller(rot).map((kontroll) => kontroll.name) : [];
    this.rensaOchVisaFalt(namn, fel);
  }

  // Rensar bara fel som skriptet själv har visat, inte kalkylatorns.
  private rensaOchVisaFalt(namn: string[], fel: Record<string, string>): void {
    rensaFaltfel(this.formular, namn, KALLA);
    visaFaltfel(this.formular, fel, KALLA);
  }

  // Går till steget med det första felet och sätter fokus på fältet (research R38 punkt 5).
  private visaFel(fel: Record<string, string>): void {
    const forsta = this.stegen
      .map((sektion, index) => ({ index, kontroll: this.forstaFelet(sektion, fel) }))
      .find((traff) => traff.kontroll !== null);
    if (forsta === undefined) return;
    this.gaTillSteg(forsta.index + 1, false);
    forsta.kontroll?.focus();
  }

  private forstaFelet(sektion: HTMLElement, fel: Record<string, string>): HTMLElement | null {
    return sektion.querySelector<HTMLElement>(
      Object.keys(fel)
        .map((namn) => `[name="${namn}"]`)
        .join(","),
    );
  }

  // --- Skicka ----------------------------------------------------------------------------------

  private skrivPris(): void {
    const summa = this.formular.querySelector<HTMLInputElement>("[name=visad_summa_inkl_moms]");
    const version = this.formular.querySelector<HTMLInputElement>("[name=prisversion]");
    if (summa) summa.value = this.pris ? String(this.pris.summa_inkl_moms) : "";
    if (version) version.value = this.pris?.prisversion ?? "";
  }

  private json(skickaIgen: string | null): Record<string, unknown> {
    const data = new FormData(this.formular);
    const text = (namn: string): string => String(data.get(namn) ?? "");
    const upp: Record<string, unknown> = {};
    for (const namn of new Set(data.keys())) upp[namn] = text(namn);
    upp.timmar = Number(data.get("timmar"));
    upp.tillval = data.getAll("tillval");
    upp.samtycke = data.get("samtycke") === "on";
    if (text("antal_gaster") !== "") upp.antal_gaster = Number(data.get("antal_gaster"));
    if (text("visad_summa_inkl_moms") !== "") {
      upp.visad_summa_inkl_moms = Number(data.get("visad_summa_inkl_moms"));
    }
    if (skickaIgen !== null) upp.skicka_igen = skickaIgen;
    return upp;
  }

  private async skicka(skickaIgen: string | null): Promise<void> {
    if (this.skickar) return;
    this.skickar = true;
    this.knapp("[data-skicka]").disabled = true; // ett dubbelklick ger bara en förfrågan
    this.visaFormularfel("");
    try {
      const svar = await this.post(skickaIgen);
      this.hanteraSvar(svar);
    } catch {
      this.visaFormularfel(this.formular.dataset.textFel ?? "");
    }
    this.skickar = false;
    this.knapp("[data-skicka]").disabled = false; // också efter ett nätverksfel
  }

  private async post(skickaIgen: string | null): Promise<Svar> {
    const svar = await fetch(this.formular.action, {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify(this.json(skickaIgen)),
    });
    const kropp = (await svar.json().catch(() => ({}))) as Record<string, unknown>;
    return { status: svar.status, kropp };
  }

  private hanteraSvar({ status, kropp }: Svar): void {
    if (status === 201) {
      this.visaKvitto(String(kropp.referens), kropp.bekraftelse_skickas !== false);
      return;
    }
    if (status === 422) this.visaFel(this.visaServerfel(kropp.fel));
    else if (status === 409 && kropp.orsak === "mojlig_dubblett") this.fraga(kropp);
    else if (status === 409 && kropp.orsak === "pris_andrat") this.nyttPris(kropp);
    else this.visaFormularfel(String(kropp.meddelande ?? this.formular.dataset.textFel ?? ""));
  }

  // Serverns fel per fält. Svarar servern med något annat är det ett allmänt fel.
  private visaServerfel(fel: unknown): Record<string, string> {
    const perFalt = typeof fel === "object" && fel !== null ? (fel as Record<string, string>) : {};
    this.rensaOchVisaFalt(Object.keys(perFalt), perFalt);
    return perFalt;
  }

  private async skickaIgen(): Promise<void> {
    const dialog = this.dialog();
    const referens = dialog.dataset.referens ?? "";
    dialog.close();
    await this.skicka(referens);
  }

  // --- Svar ------------------------------------------------------------------------------------

  private visaFormularfel(text: string): void {
    const plats = this.formular.querySelector<HTMLElement>("[data-formularfel]");
    if (plats === null) return;
    plats.textContent = text;
    plats.hidden = text === "";
  }

  private nyttPris(kropp: Record<string, unknown>): void {
    this.visaFormularfel(String(kropp.meddelande ?? ""));
    const forslag = kropp.prisforslag as Pris;
    this.pris = forslag;
    this.skrivPris();
    this.formular.dispatchEvent(new CustomEvent("nyttpris", { detail: forslag }));
    this.gaTillSteg(this.stegen.length, false);
  }

  private dialog(): HTMLDialogElement {
    const dialog = this.formular.querySelector<HTMLDialogElement>("dialog[data-dubblett]");
    if (dialog === null) throw new Error("Mallen saknar dialogen för möjlig dubblett");
    return dialog;
  }

  private fraga(kropp: Record<string, unknown>): void {
    const dialog = this.dialog();
    dialog.dataset.referens = String(kropp.referens);
    const fraga = dialog.querySelector<HTMLElement>("[data-dubblett-fraga]");
    if (fraga) fraga.textContent = String(kropp.meddelande);
    dialog.showModal();
    dialog.querySelector<HTMLElement>("[data-dubblett-ja]")?.focus();
  }

  // "Nej": den första förfrågan gäller, och inget nytt sparas (FR-056).
  private behallForsta(): void {
    const dialog = this.dialog();
    const referens = dialog.dataset.referens ?? "";
    dialog.close();
    const besked = this.formular.querySelector<HTMLElement>("[data-forsta-galler]");
    if (besked === null) return;
    besked.textContent = (besked.dataset.mall ?? "").replace("{referens}", referens);
    besked.hidden = false;
  }

  // Över taket för bekräftelser säger kvittot att ingen bekräftelse kommer via mejl (US2-15).
  private visaKvitto(referens: string, bekraftelseSkickas: boolean): void {
    const kvitto = this.formular.querySelector<HTMLElement>("[data-kvitto]");
    const falt = this.formular.querySelector<HTMLElement>("[data-referens]");
    if (kvitto === null || falt === null) return;
    falt.textContent = referens;
    this.visaBekraftelsebesked(kvitto, bekraftelseSkickas);
    for (const del of this.formular.querySelectorAll<HTMLElement>("[data-formulardel]")) {
      del.hidden = true;
    }
    kvitto.hidden = false;
    kvitto.focus();
    this.gaTillbakaTillSteg1();
  }

  private visaBekraftelsebesked(kvitto: HTMLElement, bekraftelseSkickas: boolean): void {
    const besked = kvitto.querySelector<HTMLElement>("[data-kvitto-besked]");
    const overTaket = kvitto.querySelector<HTMLElement>("[data-kvitto-over-taket]");
    if (besked !== null) besked.hidden = !bekraftelseSkickas;
    if (overTaket !== null) overTaket.hidden = bekraftelseSkickas;
  }

  // Formuläret ska bara ha en post i historiken: går vi tillbaka till posten för steg 1 blir den
  // kvittoläget (se motPopstate), så att ett tryck på bakåtknappen lämnar sidan (US2-13).
  private gaTillbakaTillSteg1(): void {
    if (this.plats === 0) {
      history.replaceState({ kvitto: true }, "");
      return;
    }
    this.vantarPaSteg1 = true;
    history.go(-this.plats);
    this.plats = 0;
  }
}

for (const formular of document.querySelectorAll<HTMLFormElement>("form[data-forfragan]")) {
  new Forfragan(formular).starta();
}
