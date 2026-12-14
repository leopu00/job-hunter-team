import Link from "next/link";
import { normalizeReason } from "@/lib/feedback-reasons";
import { REASON_LABELS } from "./exclusion-reasons";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import {
  getPositionById,
  getLatestFeedbackForLegacyId,
  isCloudDataMode,
} from "@/lib/queries";
import { gazetteerCity } from "@/lib/city-gazetteer";
import {
  getExchangeRates,
  convertCurrency,
  currencySymbol,
  formatMoneyCompact,
} from "@/lib/exchange-rates";
import {
  DISPLAY_CURRENCY_COOKIE,
  sanitizeDisplayCurrency,
} from "@/lib/display-currency";
import { countryFlag } from "@/lib/country-flag";
import {
  parseAnalysisNotes,
  parseScoreBreakdown,
  tagColor,
} from "@/lib/parse-analysis";
import { colorForFamily } from "@/lib/position-classifier";
import { sourceDisplayName } from "@/lib/case-study-sources";
import { MarkdownLite } from "@/lib/markdown-lite";
import { locales, defaultLocale, type Locale } from "@/i18n/config";
import { WriteRequestButton } from "./WriteRequestButton";
import { ApplyRequestButton } from "./ApplyRequestButton";
import { isCloudDeploy } from "@/lib/deploy-mode";
import {
  applyRequestState,
  isLinkedInAddress,
} from "@/lib/apply-request-rule";
import {
  getApplyRequestSignals,
  getWebSendsRecent,
} from "@/lib/apply-request-signals";
import { WEB_ORIGIN } from "@/lib/apply-web-cap";
import { CoverLetterRequestButton } from "./CoverLetterRequestButton";
import { ExcludeButton } from "./ExcludeButton";
import { RecheckButton } from "./RecheckButton";
import { TicketPanel } from "./TicketPanel";
import { GeocodeRequestButton } from "./GeocodeRequestButton";
import { TeamActionsSheet } from "./TeamActionsSheet";
import { FeedbackButtons } from "./FeedbackButtons";
import UserNote from "./UserNote";
import { verdictOf, type Verdict } from "@/lib/position-verdict";
import PositionMapCardLazy from "./PositionMapCardLazy";
import PrevNextNav from "./PrevNextNav";
import { CvDownloadButton } from "./CvDownloadButton";
import MarkSeenAfterView from "@/app/components/MarkSeenAfterView";
import { Avatar } from "@/app/components/Avatar";
import { isLocalRequest } from "@/lib/auth";
import {
  PUBLIC_STATE_COLORS,
  publicApplicationState,
  publicPositionStateLabel,
} from "@/lib/position-state";
import {
  isDeclarableOutcome,
  type DeclarableOutcome,
} from "@/lib/applications/outcome";
import { isSupabaseConfigured } from "@/lib/workspace";
import { makeT } from "@/lib/i18n-dict";
import { formatPositionEventStamp } from "@/lib/position-event-stamp";
import { SCORE_COMPONENT_LIMITS, barFill } from "@/lib/score-ranges";
import { T } from "./page.i18n";
import { resolveCoverLetterPdfFileName } from "@/lib/position-document-file.server";
import { activeRescoreTicket } from "@/lib/rescore-ticket";
import { RescoreRequestButton } from "./RescoreRequestButton";
import { ScoreAssessedAt } from "./ScoreAssessedAt";
import { OverviewScoreBadge } from "./OverviewScoreBadge";
import { OverviewFactRow, OverviewFacts } from "./OverviewFacts";
import { ExclusionDecidedAt } from "./ExclusionDecidedAt";
import { T as SCAM_T } from "@/lib/scam-signals.i18n";
import { IconAlert, IconExternal } from "../icons";

/**
 * `applications.response` è TEXT libero: solo i valori DICHIARABILI accendono
 * un pulsante. `ghosted` non ne accende nessuno — lo deriva il Mentor dal
 * silenzio, non lo clicca l'utente — e un valore fuori vocabolario non deve
 * far sembrare selezionato un esito che non è quello.
 */
function declaredOutcome(
  value: string | null | undefined,
): DeclarableOutcome | null {
  return isDeclarableOutcome(value) ? value : null;
}

// Normalizzazione dei valori a vocabolario chiuso che l'Analista scrive in
// inglese (es. "not specified", "mandatory"): per le altre stringhe aperte
// (anni, nomi lingua, livelli seniority) si rende il valore grezzo.
const VAL: Record<string, Record<string, string>> = {
  "not specified": {
    it: "non specificato",
    en: "not specified",
    hu: "nincs megadva",
    es: "no especificado",
    de: "nicht angegeben",
    fr: "non spécifié",
    pt: "não especificado",
  },
  "not required": {
    it: "non richiesta",
    en: "not required",
    hu: "nem szükséges",
    es: "no requerida",
    de: "nicht erforderlich",
    fr: "non requise",
    pt: "não exigida",
  },
  "not mentioned": {
    it: "non indicato",
    en: "not mentioned",
    hu: "nincs említve",
    es: "no mencionado",
    de: "nicht erwähnt",
    fr: "non mentionné",
    pt: "não mencionado",
  },
  mandatory: {
    it: "obbligatoria",
    en: "mandatory",
    hu: "kötelező",
    es: "obligatoria",
    de: "obligatorisch",
    fr: "obligatoire",
    pt: "obrigatória",
  },
  required: {
    it: "richiesta",
    en: "required",
    hu: "szükséges",
    es: "requerida",
    de: "erforderlich",
    fr: "requise",
    pt: "exigida",
  },
  preferred: {
    it: "preferita",
    en: "preferred",
    hu: "előnyben",
    es: "preferida",
    de: "bevorzugt",
    fr: "souhaitée",
    pt: "preferida",
  },
};

const VERDICT_COLORS: Record<string, string> = {
  PASS: "var(--color-green)",
  NEEDS_WORK: "var(--color-yellow)",
  REJECT: "var(--color-red)",
};

// Colore di un sotto-punteggio relativo al SUO massimo (stack /40, remote
// /25, …): un 26/40 (65%) è "buono", non "rosso". Il colore precedente
// usava soglie assolute → tutte le barre apparivano rosse anche con fit ok.
// Le cinque dimensioni nell'ordine in cui si leggono. Il massimo viene da
// `score-ranges.ts`: prima era scritto a mano qui accanto a ogni barra, sesta
// copia dello stesso righello — e le copie a mano sono il modo in cui i tetti
// hanno divergiuto senza che nessun test lo vedesse.
const SCORE_DIMENSIONS = [
  { column: "stack_match", labelKey: "sb_stack_match", why: "stack" },
  { column: "remote_fit", labelKey: "sb_remote_fit", why: "remote" },
  { column: "salary_fit", labelKey: "sb_salary_fit", why: "salary" },
  {
    column: "experience_fit",
    labelKey: "sb_experience_fit",
    why: "experience",
  },
  { column: "strategic_fit", labelKey: "sb_strategic_fit", why: "strategic" },
] as const;

function ratioColor(value: number | null, max: number) {
  if (value == null || max <= 0) return "var(--color-dim)";
  // Fuori scala non è "fit eccellente", è una misura rotta: senza questo ramo
  // un 18/15 fa 120%, cade nel >=70% e si tinge di verde — cioè il caso da
  // segnalare era quello che sembrava migliore di tutti.
  if (value > max) return "var(--color-red)";
  const pct = (value / max) * 100;
  if (pct >= 70) return "var(--color-green)";
  if (pct >= 45) return "var(--color-yellow)";
  return "var(--color-red)";
}

function ScoreBar({
  label,
  value,
  max,
  detail,
  overCapLabel,
}: {
  label: string;
  value: number | null;
  max: number;
  // Razionale della dimensione (scores.breakdown, RULE-09 Scorer): se
  // presente la riga diventa espandibile via <details> nativo — niente
  // JS client, funziona anche nel render server.
  detail?: string;
  // Frase mostrata quando `value` supera `max`. Arriva dall'esterno perché
  // questo componente vive fuori dal render della pagina e non ha `t`.
  overCapLabel: string;
}) {
  // La barra si ferma al pieno, e `over` dice che il numero è fuori scala: il
  // clamp da solo nasconderebbe il difetto invece di chiuderlo. Il numero vero
  // resta scritto accanto, non normalizzato. Logica in `score-ranges.ts`
  // perché è quella coperta dai test.
  const { pct, over } = barFill(value, max);
  const color = ratioColor(value, max);
  const row = (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-3">
        <span className="text-[10px] text-[var(--color-dim)] w-28 shrink-0">
          {label}
        </span>
        <div
          className="flex-1 h-1 rounded-full overflow-hidden"
          style={{ background: "var(--color-border)" }}
        >
          <div
            className="h-full rounded-full transition-all"
            style={{ width: `${pct}%`, background: color }}
          />
        </div>
        <span
          className="text-[11px] font-semibold w-12 text-right tabular-nums"
          style={{ color }}
        >
          {value ?? "—"}
          <span className="text-[var(--color-dim)] font-normal">/{max}</span>
        </span>
        {/* Slot fisso per il chevron: mantiene allineate le barre con e
          senza razionale. */}
        <span className="w-3 shrink-0 flex items-center justify-center">
          {detail && (
            <svg
              viewBox="0 0 10 6"
              className="w-2.5 h-2.5 text-[var(--color-dim)] transition-transform group-open:rotate-180"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M1 1l4 4 4-4" />
            </svg>
          )}
        </span>
      </div>
      {over && (
        <div className="flex items-start gap-1.5 pl-28 pr-[3.75rem] text-[10px] leading-snug text-[var(--color-red)]">
          <span aria-hidden="true">▲</span>
          <span>{overCapLabel}</span>
        </div>
      )}
    </div>
  );
  if (!detail) return row;
  return (
    <details className="group">
      <summary className="list-none cursor-pointer [&::-webkit-details-marker]:hidden">
        {row}
      </summary>
      <MarkdownLite
        text={detail}
        className="mt-1.5 mb-1 ml-1 pl-3 border-l-2 border-[var(--color-border)] text-[11px] text-[var(--color-muted)] leading-relaxed"
      />
    </details>
  );
}

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function PositionDetailPage({ params }: PageProps) {
  const { id } = await params;

  // Locale corrente dalla fonte unica: il cookie NEXT_LOCALE.
  const cookieStore = await cookies();
  const cookieLocale = cookieStore.get("NEXT_LOCALE")?.value;
  const locale: Locale =
    cookieLocale && (locales as string[]).includes(cookieLocale)
      ? (cookieLocale as Locale)
      : defaultLocale;
  const t = makeT(T, locale);
  const scamT = makeT(SCAM_T, locale);

  const data = await getPositionById(id);

  if (!data) notFound();

  // [JHT-CLOSER] Lo stato del bottone «candidati» si calcola qui, sul server,
  // dalla stessa regola che applicano la route e il gate del box.
  const applyState = applyRequestState({
    status: data.position.status,
    apply_requested: data.position.apply_requested === true,
    apply_requested_at: data.position.apply_requested_at ?? null,
    application: data.application
      ? {
          applied: data.application.applied === true,
          applied_at: data.application.applied_at ?? null,
          applied_via: data.application.applied_via ?? null,
        }
      : null,
    ...(await getApplyRequestSignals(data.position.id)),
  });
  // Il tetto giornaliero delle candidature autorizzate dal sito: solo se questa lo è e aspetta, si legge
  // quante ne sono già partite oggi (il giorno lo decide il browser, che conosce quello dell'utente).
  const webSentAt =
    applyState.kind === "authorised" &&
    data.position.apply_requested_by === WEB_ORIGIN
      ? await getWebSendsRecent()
      : [];
  // Sul cloud l'id del box è `legacy_id`; nel jobs.db la colonna non esiste e
  // l'id della riga È l'id del box, quello che la route si aspetta.
  const applyLegacyId =
    data.position.legacy_id ??
    (/^\d+$/.test(data.position.id) ? Number(data.position.id) : null);

  // NB: data.highlights esiste ancora nel DB ma è segnale interno per gli
  // agenti (Scorer/Capitano) — la card Pro/Contro duplicava jd_summary,
  // note del team e razionale dello score (contratto contenuti 2026-07-23).
  const { position, score, company, application, tickets } = data;
  // O-22: nota privata. Da O-33 arriva da entrambe le sponde — dal jobs.db
  // col box acceso, dalla tabella cloud (mig 069) a box spento — quindi `null`
  // qui vuol dire «non ne hai ancora scritta una», non «non si può».
  //
  // Il nome della tabella NON si scrive qui di proposito: chi lo nomina entra
  // nella scansione di user-note-origin.test.ts, che pretende consapevolezza
  // di `origin` da chi tocca quella tabella. Questa pagina non la tocca — la
  // legge `getPositionById` — e ci passerebbe solo perché la parola «origin»
  // capita dentro «originale»: un verde che non prova niente.
  const userNote = data.userNote?.body ?? null;
  // Razionale dello score. `perDimension` (RULE-09) va espandibile sotto la
  // barra corrispondente; `rest` è ciò che non appartiene a una dimensione —
  // i breakdown vecchi, che restano visibili sotto le barre insieme alle
  // note invece di sparire.
  const scoreWhy = parseScoreBreakdown(score?.breakdown);
  // `scored_at` appartiene alla riga score e viene riscritto dallo Scorer
  // insieme alla valutazione. Non usare `positions.updated_at`: cambia anche
  // per azioni estranee allo score e farebbe sembrare fresca una misura vecchia.
  const scoreAssessedAt = formatPositionEventStamp(score?.scored_at, locale);
  // Quando è stata decisa l'esclusione. Due sorgenti, una per mano: la
  // decisione manuale ha il proprio timestamp atomico su `user_excluded_at`;
  // quella del team no — l'Analista scrive stato e motivo, e l'ora della
  // transizione a «esclusa» sta nell'event-log (`exclusionEventAt`, letto da
  // `getPositionById`). Fino a O-41 il riquadro sapeva dire QUANDO solo nel
  // primo caso, cioè quasi mai: escludere è soprattutto mestiere del team.
  //
  // L'ordine non è arbitrario: se l'utente ha escluso, quella è LA decisione,
  // e l'event-log potrebbe portare una transizione automatica successiva.
  // Nessuna delle due? Nessuna data. Non si ripiega su `updated_at`,
  // `found_at` o `last_checked`: cambiano per eventi diversi e farebbero
  // sembrare recente un'esclusione vecchia.
  const exclusionStamp = position.user_excluded_at ?? data.exclusionEventAt;
  const exclusionDecidedAt = formatPositionEventStamp(exclusionStamp, locale);
  const rescoreTicket = activeRescoreTicket(tickets);

  // Analisi semi-strutturata dell'Analista (campo notes) → metadati,
  // motivo esclusione, disallineamenti, prosa. Vedi lib/parse-analysis.
  const analysis = parseAnalysisNotes(position.notes);
  const vt = (v: string) => {
    const k = v.trim().toLowerCase();
    return VAL[k]?.[locale] ?? VAL[k]?.en ?? v;
  };

  // Modalità di accesso ai file: cloud (web pubblico → bridge on-demand) vs
  // local (desktop → link diretto). Stesso criterio di /api/profile/files.
  const cloudMode = isSupabaseConfigured && !(await isLocalRequest());

  // Ultimo giudizio dell'utente (event-log condiviso con /swipe) →
  // inizializza i bottoni feedback nel popup. Il gate è la modalità DATI
  // (Supabase vs workspace locale), non cloudMode: quello guarda da dove
  // arriva la RICHIESTA e in dev locale sarebbe sempre false.
  const feedbackEnabled = await isCloudDataMode();
  const fb =
    feedbackEnabled && position.legacy_id != null
      ? await getLatestFeedbackForLegacyId(position.legacy_id)
      : null;
  const initialVerdict: Verdict | null = fb
    ? verdictOf(fb.action, fb.score)
    : null;

  // Card Località: per il full remote niente mappa (nessun posto dove
  // pinnare) ma la card c'è comunque — indica "Da remoto" e l'HQ
  // dell'azienda (scelta utente 22/07). Per il resto pin a LIVELLO CITTÀ —
  // ufficio esatto se geocodato, altrimenti gazetteer città→coordinate
  // (scelta utente 19/07: niente zoom sulla via).
  const isFullRemote = position.remote_type === "full_remote";
  const locCity = (position.loc_city ?? "").trim() || null;
  const locCountry = (position.loc_country ?? "").trim() || null;
  const hasLocationCard =
    isFullRemote || Boolean(locCity || locCountry || position.location);
  const mapCoords =
    !isFullRemote && position.office_lat != null && position.office_lon != null
      ? { lat: position.office_lat, lon: position.office_lon }
      : !isFullRemote
        ? gazetteerCity(locCountry, locCity)
        : null;
  const flag = countryFlag(position.loc_country_code ?? null, locCountry);
  // Indirizzo ESATTO dell'ufficio (office-geocoding): mostrato solo quando è
  // davvero un indirizzo (verificato o con civico) — il fallback città-paese
  // duplicherebbe il testo della card. Il link apre Google Maps (universal
  // link: app sul telefono, browser altrove) cercando l'INDIRIZZO testuale,
  // non le coordinate: così Maps mostra la via col civico, non un punto
  // anonimo "41°24'16.9\"N" (feedback utente 20/07).
  // Il livello di precisione (JHT-T04) decide cosa è un indirizzo: `address` lo è, `street` è una via
  // SENZA civico (mostrata, ma detto), il resto è una zona e non si presenta come un indirizzo. Una
  // riga senza livello (cloud non ancora migrato) segue la regola di prima.
  const precision = position.location_precision ?? null;
  const streetOnly = precision === "street";
  const exactAddress =
    position.office_address &&
    position.office_lat != null &&
    position.office_lon != null &&
    (precision === "address" ||
      streetOnly ||
      (precision === null &&
        (position.office_verified === true ||
          /\d/.test(position.office_address))))
      ? position.office_address
      : null;
  const mapsUrl = exactAddress
    ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(exactAddress)}`
    : null;
  // Basename dei PDF: i path nel DB sono assoluti sul container VPS, ma il
  // bridge e il file-serving locale risolvono per basename. Per la cover
  // letter il file inventory e' il fallback: vecchi Writer potevano lasciare
  // il PDF sul disco senza collegarlo in applications.cl_pdf_path (O-72).
  const cvFileName = application?.cv_pdf_path?.split("/").pop() || null;
  const clFileName = await resolveCoverLetterPdfFileName({
    explicitPath: application?.cl_pdf_path,
    legacyId: position.legacy_id,
    cloudMode,
  });

  // Valuta di visualizzazione (Impostazioni → Valuta stipendi): valuta
  // diversa da quella dell'annuncio → importo convertito ("≈") con
  // l'originale compatto tra parentesi, così il numero resta confrontabile
  // con le altre posizioni senza perdere il dato dichiarato.
  const displayCurrency = sanitizeDisplayCurrency(
    cookieStore.get(DISPLAY_CURRENCY_COOKIE)?.value,
  );
  const rates = await getExchangeRates();

  function formatSalary(
    min: number | null,
    max: number | null,
    currency?: string | null,
  ) {
    if (!min && !max) return null;
    const from = currency ?? "EUR";
    if (from === displayCurrency) {
      if (min && max)
        return `${from} ${min.toLocaleString()} – ${max.toLocaleString()}`;
      if (min) return `${from} ${min.toLocaleString()}+`;
      return null;
    }
    const conv = (v: number) =>
      Math.round(convertCurrency(v, from, displayCurrency, rates));
    const sym = currencySymbol(displayCurrency);
    const orig =
      min && max
        ? `${from} ${formatMoneyCompact(min)}–${formatMoneyCompact(max)}`
        : `${from} ${formatMoneyCompact((min ?? max)!)}+`;
    if (min && max)
      return `≈ ${sym}${conv(min).toLocaleString()} – ${conv(max).toLocaleString()} (${orig})`;
    if (min) return `≈ ${sym}${conv(min).toLocaleString()}+ (${orig})`;
    return null;
  }

  // Card Panoramica (prima card in assoluto): score + stipendio + modalità +
  // categoria — i fatti decisivi tolti dall'header (19/07).
  //
  // O-32: quando ci sono ENTRAMBI vince il DICHIARATO. È scritto
  // nell'annuncio; la stima è un'ipotesi del team e vale solo dove il
  // dichiarato manca. Mostrare 35-60k su un annuncio che dichiara 12-24k fa
  // investire tempo su un'offerta che l'utente avrebbe scartato — e un
  // numero sembra un fatto, quindi nessuno va a controllare. Era già la
  // regola della vecchia dashboard statica del box (generate_dashboard.py,
  // tolta l'08/10): has_declared prima di has_estimated.
  const salaryEst = formatSalary(
    position.salary_estimated_min,
    position.salary_estimated_max,
    position.salary_estimated_currency,
  );
  const salaryDecl = formatSalary(
    position.salary_declared_min,
    position.salary_declared_max,
    position.salary_declared_currency,
  );
  // "Trovata 2026-07-17 (2 giorni fa)" — età calcolata al render server;
  // la pagina è force-dynamic quindi non resta congelata in una build.
  const foundDate = position.found_at.slice(0, 10);
  const foundDays = Math.max(
    0,
    Math.floor((Date.now() - Date.parse(foundDate)) / 86_400_000),
  );
  const foundAge =
    foundDays === 0
      ? t("o_today")
      : foundDays === 1
        ? t("o_yesterday")
        : t("o_days_ago").replace("{n}", String(foundDays));
  // Posizione esclusa → il motivo è SEMPRE visibile in Panoramica
  // (regola utente 22/07): esclusione manuale → causa scelta + nota
  // (mig 041); esclusione agente → tag EXCLUDED nelle notes (skill
  // db-update); righe legacy senza motivo → fallback esplicito.
  const isExcluded = position.status === "excluded";
  let exclusionByUser = false;
  let exclusionText: string | null = null;
  if (isExcluded) {
    const code = position.user_excluded_reason;
    if (code) {
      exclusionByUser = true;
      // Un codice del vecchio elenco (righe non ancora migrate) si legge come
      // «Altro»; nessun testo libero viene mai mostrato come etichetta.
      const known = normalizeReason(code);
      const label = known ? REASON_LABELS[locale][known] : code;
      const note = (position.user_excluded_note ?? "").trim();
      exclusionText =
        code === "other" && note ? note : note ? `${label} — ${note}` : label;
    } else if (analysis.excluded) {
      exclusionText =
        `${analysis.excluded.tag ? `[${analysis.excluded.tag}] ` : ""}${analysis.excluded.text}`.trim();
    } else {
      exclusionText = t("not_specified");
    }
  }
  // Il pannello «Feedback e richieste»: il suo pulsante vive nella Panoramica, subito sotto i pulsanti
  // di giudizio, e il pannello non ripete i 4 giudizi (una serie sola, quella della Panoramica).
  const teamActions =
    position.legacy_id != null ? (
      <TeamActionsSheet
        active={
          initialVerdict != null ||
          position.geocode_requested === true ||
          position.recheck_requested === true ||
          position.write_requested === true ||
          !!position.user_excluded_reason ||
          tickets.some((tk) => tk.status !== "resolved")
        }
        actions={
          <>
            {/* Geocoding-on-demand (V8): l'utente richiede coordinate
                ufficio precise. Sempre attivo: l'Analista skippa
                autonomamente quando non ha materiale geografico utile
                (vedi BACKLOG [Cloud Sync — Geocoding opt-in/out]). */}
            <GeocodeRequestButton
              legacyId={position.legacy_id}
              initialRequested={position.geocode_requested === true}
              alreadyGeocoded={position.office_geocoded === true}
            />
            {/* Recheck ON-DEMAND (mig 042): il recheck non è più
                automatico, l'utente lo richiede qui → l'Analista
                ri-verifica la liveness. */}
            <RecheckButton
              legacyId={position.legacy_id}
              initialRequested={position.recheck_requested === true}
              lastOpenCheck={position.last_open_check}
            />
            {/* Stessa pipeline dei ticket liberi: il kind rende la
                destinazione Scorer deterministica e lo stato impedisce
                di aprire una seconda rivalutazione mentre la prima è in
                attesa o assegnata. */}
            <RescoreRequestButton
              legacyId={position.legacy_id}
              initialStatus={
                rescoreTicket?.status === "open" ||
                rescoreTicket?.status === "assigned"
                  ? rescoreTicket.status
                  : null
              }
              disabled={score == null}
            />
            {(() => {
              // Writer-on-demand (V6): il button e' visibile solo se la
              // posizione e' nello stato giusto. Il Capitano spawna lo
              // Scrittore quando il flag e' acceso (vedi BACKLOG
              // [JHT-WRITER-ON-DEMAND]).
              const wrongStatus = position.status !== "scored";
              const alreadyWriting = application != null;
              const isDisabled = wrongStatus || alreadyWriting;
              const reason = alreadyWriting
                ? t("cv_in_progress")
                : wrongStatus
                  ? t("cv_only_from_scored").replace(
                      "{status}",
                      position.status,
                    )
                  : undefined;
              return (
                <WriteRequestButton
                  legacyId={position.legacy_id}
                  initialRequested={
                    position.write_requested === true &&
                    position.write_request_kind !== "cover_letter"
                  }
                  disabled={isDisabled}
                  disabledReason={reason}
                />
              );
            })()}
            <CoverLetterRequestButton
              legacyId={position.legacy_id}
              initialRequested={
                position.write_requested === true &&
                position.write_request_kind === "cover_letter"
              }
              disabled={application == null}
            />
            {/* Esclusione manuale utente (mig 041): l'utente esclude
                l'offerta con una causa → status 'excluded', gli agenti
                smettono di ri-verificarne la liveness. */}
            <ExcludeButton
              legacyId={position.legacy_id}
              status={position.status}
              initialReason={position.user_excluded_reason ?? null}
            />
          </>
        }
        tickets={
          <TicketPanel
            legacyId={position.legacy_id}
            tickets={tickets}
            hideTitle
          />
        }
      />
    ) : null;

  // Panoramica SEMPRE presente: da 20/07 ospita anche titolo e azienda
  // (l'header nudo è sparito) e la fila dei giudizi in coda.
  const overviewCard = (
    <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-4 hover:border-[var(--color-border-glow)] transition-colors">
      <div className="section-label mb-3">{t("overview")}</div>
      {/* Layout compatto (feedback 22/07, "come sul telefono"): su desktop
          titolo+azienda a sinistra e il gruppo score+fatti adiacente a
          destra, tutto su una fascia — niente zone vuote. Su mobile il
          gruppo va a capo sotto il titolo (score a sinistra, fatti a
          destra), che è la resa già approvata. */}
      {/* Fra lg e xl la pagina è a due colonne e questa card è larga ~630 px:
          score+fatti (~360 px) lasciavano al titolo una colonna da 190 px
          (nove righe per un titolo lungo). Lì il gruppo va a capo come su
          mobile; da xl, dove la card ha spazio, torna accanto al titolo. */}
      <div className="flex flex-col md:flex-row lg:flex-col xl:flex-row md:items-center lg:items-stretch xl:items-center gap-3 md:gap-6">
        <div className="min-w-0 md:flex-1">
          <h1 className="text-lg md:text-xl font-bold tracking-tight text-[var(--color-white)] mb-1">
            {position.title}
          </h1>
          <div className="flex items-center gap-x-2.5 gap-y-1 flex-wrap">
            <span className="text-[13px] text-[var(--color-base)] font-medium">
              {position.company}
            </span>
            {position.location && !hasLocationCard && (
              <span className="text-[11px] text-[var(--color-muted)]">
                · {position.location}
              </span>
            )}
          </div>
        </div>
        <div
          className={`grid w-full min-w-0 items-center gap-4 md:w-auto md:gap-6 lg:w-full xl:w-auto ${
            score
              ? "grid-cols-[3.5rem_minmax(0,1fr)] md:grid-cols-[3.5rem_minmax(15rem,auto)] lg:grid-cols-[3.5rem_minmax(0,1fr)] xl:grid-cols-[3.5rem_minmax(15rem,auto)]"
              : "grid-cols-1 md:min-w-60 lg:min-w-0 xl:min-w-60"
          }`}
        >
          {score && <OverviewScoreBadge score={score.total_score} />}
          {/* Fatti: ogni label e' legata strutturalmente alla propria cella;
              la colonna valore conserva spazio utile anche su mobile. */}
          <OverviewFacts>
            {(salaryDecl || salaryEst) && (
              <OverviewFactRow
                factId="salary"
                label={t(
                  salaryDecl ? "d_salary_declared" : "d_salary_estimated",
                )}
              >
                {(salaryDecl ?? salaryEst)!}
              </OverviewFactRow>
            )}
            {position.remote_type && (
              <OverviewFactRow factId="work-mode" label={t("o_mode")}>
                {t(`rt_${position.remote_type}`)}
              </OverviewFactRow>
            )}
            {position.role_family && (
              <OverviewFactRow factId="category" label={t("o_category")}>
                <span className="inline-flex items-center gap-1.5 max-w-full">
                  <span
                    className="w-2 h-2 rounded-full shrink-0"
                    style={{
                      background: colorForFamily(position.role_family.trim()),
                    }}
                    aria-hidden="true"
                  />
                  <span className="truncate">{position.role_family}</span>
                </span>
              </OverviewFactRow>
            )}
            {position.source && (
              <OverviewFactRow factId="source" label={t("d_source")}>
                {position.url ? (
                  <a
                    href={position.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[var(--color-blue)] hover:text-[var(--color-bright)] no-underline transition-colors"
                  >
                    {sourceDisplayName(position.source)} <IconExternal />
                  </a>
                ) : (
                  sourceDisplayName(position.source)
                )}
              </OverviewFactRow>
            )}
            <OverviewFactRow factId="found" label={t("d_found")}>
              {`${foundDate} (${foundAge})`}
            </OverviewFactRow>
          </OverviewFacts>
        </div>
      </div>
      {/* Banner motivo esclusione: sempre presente su una posizione
          esclusa, chiunque l'abbia esclusa. */}
      {isExcluded && (
        <div
          className="mt-4 rounded-lg border p-3"
          style={{
            borderColor: "var(--color-red)",
            background: "color-mix(in srgb, var(--color-red) 9%, transparent)",
          }}
        >
          <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-red)] mb-1">
            {exclusionByUser ? t("excl_by_user") : t("excl_by_team")}
          </div>
          <ExclusionDecidedAt
            label={t("exclusion_decided_at")}
            excludedAt={exclusionStamp}
            formatted={exclusionDecidedAt}
          />
          <p className="text-[11px] text-[var(--color-base)] leading-relaxed">
            {exclusionText}
          </p>
        </div>
      )}
      {/* JHT-T06 — segnali anti-truffa deterministici: un avviso con i motivi,
          mai un'esclusione (la posizione e il suo stato restano com'erano). */}
      {position.scam_signals && (
        <div
          data-testid="scam-signals"
          className="mt-4 rounded-lg border p-3"
          style={{
            borderColor: "var(--color-orange)",
            background:
              "color-mix(in srgb, var(--color-orange) 9%, transparent)",
          }}
        >
          <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-orange)] mb-1">
            {scamT("title")}
          </div>
          <ul className="list-disc pl-4 text-[11px] text-[var(--color-base)] leading-relaxed">
            {position.scam_signals.codes.map((code) => (
              <li key={code}>{scamT(code)}</li>
            ))}
          </ul>
          <p className="mt-1 text-[10.5px] text-[var(--color-dim)]">
            {scamT("note")}
          </p>
        </div>
      )}
      {/* Giudizio rapido in coda alla Panoramica: stessa fila di /swipe
            (evidenzia quello già dato; resta anche nel popup). */}
      {/* L'identità che la route usa è l'id NUMERICO della posizione: in
          locale `legacy_id` non esiste (è una colonna del cloud), e legare
          il pannello a quello lo faceva sparire proprio sul box, cioè dove
          la nota vive. */}
      <div className="mt-4">
        <UserNote
          legacyId={Number(position.legacy_id ?? position.id)}
          initialNote={userNote}
        />
      </div>
      {feedbackEnabled && position.legacy_id != null && (
        <div className="mt-4 border-t border-[var(--color-border)] pt-4">
          <FeedbackButtons
            legacyId={position.legacy_id}
            initialVerdict={initialVerdict}
            // O-102: `response` è la progressione di `applied`, non il suo
            // contrario. Guardare solo 'applied' spegnerebbe il bottone della
            // candidatura appena l'utente dichiara com'è andata — e la
            // candidatura, quella, è comunque partita.
            initialApplied={
              position.status === "applied" || position.status === "response"
            }
            initialAppliedAt={application?.applied_at ?? null}
            initialOutcome={declaredOutcome(application?.response)}
            // O-105: il perché già dato, così il campo si riapre com'era
            // invece di sembrare vuoto e farlo riscrivere.
            initialRejectionReason={application?.rejection_reason ?? null}
            initialRejectionNote={application?.rejection_note ?? null}
          />
        </div>
      )}
      {teamActions && (
        <div className="mt-3" data-testid="team-actions-trigger">
          {teamActions}
        </div>
      )}
    </div>
  );

  // Card Località: città + paese (bandiera) + mini-mappa zoomabile col pin.
  // CON mappa → prima card della colonna principale (prima della JD, scelta
  // utente 19/07); senza mappa → tra i metadati della colonna destra.
  const locationCard = hasLocationCard ? (
    <div
      id="location"
      className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-4 hover:border-[var(--color-border-glow)] transition-colors"
    >
      <div className="section-label mb-3">{t("location")}</div>
      <div
        className={`flex items-start justify-between gap-3 ${mapCoords ? "mb-3" : ""}`}
      >
        <div className="flex items-center gap-2.5 min-w-0">
          {flag && (
            <span className="text-[24px] leading-none" aria-hidden="true">
              {flag}
            </span>
          )}
          <div className="min-w-0">
            <div className="text-[13px] font-semibold text-[var(--color-white)] truncate">
              {isFullRemote
                ? t("rt_full_remote")
                : (locCity ?? position.location)}
            </div>
            {locCountry && (
              <div className="text-[11px] text-[var(--color-muted)]">
                {locCountry}
              </div>
            )}
          </div>
        </div>
        {exactAddress && mapsUrl && (
          <a
            href={mapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            title={t("open_in_maps")}
            className="max-w-[55%] shrink-0 text-right text-[10px] leading-snug text-[var(--color-blue)] no-underline transition-colors hover:text-[var(--color-bright)]"
          >
            {exactAddress}
            {streetOnly && ` (${t("address_street_only")})`} <IconExternal />
          </a>
        )}
      </div>
      {/* Full remote: nessuna mappa, ma l'HQ dell'azienda sì — con
          fallback esplicito quando l'arricchimento non l'ha trovato. */}
      {isFullRemote && (
        <div className="mt-3 pt-3 border-t border-[var(--color-border)] flex items-baseline gap-3">
          <span className="text-[10px] text-[var(--color-dim)]">
            {t("c_hq")}
          </span>
          <span className="text-[11px] text-[var(--color-base)] min-w-0 break-words">
            {company?.hq?.trim() || t("not_specified")}
          </span>
        </div>
      )}
      {mapCoords && (
        <PositionMapCardLazy lat={mapCoords.lat} lon={mapCoords.lon} />
      )}
    </div>
  ) : null;

  return (
    <div style={{ animation: "fade-in 0.35s ease both" }}>
      {/* Dopo 2s di permanenza la posizione perde il marker "nuova"
          (stato client-side, vedi lib/seen-positions). Si usa position.id
          perché è lo stesso id dei link riga nelle tabelle. */}
      <MarkSeenAfterView id={position.id} />
      {/* ── Breadcrumb ──────────────────────────────────────────── */}
      <div className="flex items-center gap-2 mb-6 text-[10px]">
        <Link
          href="/dashboard"
          className="text-[var(--color-dim)] hover:text-[var(--color-muted)] no-underline transition-colors"
        >
          {t("bc_dashboard")}
        </Link>
        <span className="text-[var(--color-border)]">/</span>
        <Link
          href="/positions"
          className="text-[var(--color-dim)] hover:text-[var(--color-muted)] no-underline transition-colors"
        >
          {t("bc_positions")}
        </Link>
        <span className="text-[var(--color-border)]">/</span>
        <span className="text-[var(--color-muted)]">
          {position.legacy_id
            ? `JHT-${String(position.legacy_id).padStart(3, "0")}`
            : position.id.slice(0, 8)}
        </span>
      </div>

      {/* Precedente/Prossima SUBITO sotto il breadcrumb (scelta utente
          20/07): sequenza della lista con filtri e ordinamento correnti.
          Titolo e azienda vivono nella card Panoramica. */}
      <div className="mb-5 -mt-2">
        <PrevNextNav id={position.id} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* ── Left column ─────────────────────────────────────── */}
        <div className="lg:col-span-2 space-y-6">
          {/* Panoramica: score, stipendio, modalità, categoria. */}
          {overviewCard}

          {/* Località CON mappa: prima della descrizione. */}
          {mapCoords && locationCard}

          {/* Job description — sintesi ottimizzata dell'Analista (jd_summary,
              markdown, lingua utente). Fallback al testo grezzo per le
              posizioni legacy non ancora ri-analizzate. */}
          {(position.jd_summary ||
            position.jd_text ||
            position.requirements) && (
            <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-5 hover:border-[var(--color-border-glow)] transition-colors">
              <div className="section-label mb-3">{t("job_description")}</div>
              {position.jd_summary ? (
                <>
                  <MarkdownLite
                    text={position.jd_summary}
                    className="text-[12px] text-[var(--color-base)] leading-relaxed"
                  />
                </>
              ) : (
                <>
                  {position.requirements && (
                    <div className="mb-4">
                      <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                        {t("requirements")}
                      </div>
                      <pre className="text-[11px] text-[var(--color-muted)] leading-relaxed whitespace-pre-wrap font-sans">
                        {position.requirements.slice(0, 2000)}
                        {position.requirements.length > 2000 ? "…" : ""}
                      </pre>
                    </div>
                  )}
                  {position.jd_text && (
                    <div>
                      <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                        {t("full_description")}
                      </div>
                      <pre className="text-[11px] text-[var(--color-muted)] leading-relaxed whitespace-pre-wrap font-sans">
                        {position.jd_text.slice(0, 3000)}
                        {position.jd_text.length > 3000 ? "…" : ""}
                      </pre>
                    </div>
                  )}
                </>
              )}
              {/* L'unico «Annuncio originale» della pagina: un pulsante a destra in fondo al riquadro. */}
              {position.url && (
                <div className="mt-4 flex justify-end">
                  <a
                    href={position.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-testid="original-listing"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border text-[11px] font-semibold no-underline transition-colors hover:bg-[var(--color-row)]"
                    style={{
                      borderColor: "var(--color-blue)",
                      color: "var(--color-blue)",
                    }}
                  >
                    {t("original_listing")} <IconExternal />
                  </a>
                </div>
              )}
            </div>
          )}

          {/* Score breakdown */}
          {score && (
            <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-5 hover:border-[var(--color-border-glow)] transition-colors">
              <div className="section-label mb-4">{t("score_breakdown")}</div>
              <ScoreAssessedAt
                label={t("score_assessed_at")}
                scoredAt={score.scored_at}
                formatted={scoreAssessedAt}
              />
              <div className="space-y-3">
                {SCORE_DIMENSIONS.map((d) => (
                  <ScoreBar
                    key={d.column}
                    label={t(d.labelKey)}
                    value={score[d.column]}
                    max={SCORE_COMPONENT_LIMITS[d.column]}
                    detail={scoreWhy.perDimension[d.why]}
                    overCapLabel={t("sb_over_cap")}
                  />
                ))}
              </div>
              {/* Sotto le barre: il commento che vale per l'intero score.
                  `rest` è il breakdown non attribuibile a una dimensione —
                  senza di lui gli score vecchi perderebbero il loro testo. */}
              {(scoreWhy.rest || score.notes) && (
                <div className="mt-4 border-t border-[var(--color-border)] pt-3 space-y-3">
                  {scoreWhy.rest && (
                    <MarkdownLite
                      text={scoreWhy.rest}
                      className="text-[11px] text-[var(--color-muted)] leading-relaxed"
                    />
                  )}
                  {score.notes && (
                    <MarkdownLite
                      text={score.notes}
                      className="text-[11px] text-[var(--color-muted)] leading-relaxed"
                    />
                  )}
                </div>
              )}
            </div>
          )}

          {/* Application */}
          {application && (
            <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-5 hover:border-[var(--color-border-glow)] transition-colors">
              <div className="section-label mb-4">{t("application")}</div>

              {/* Stato candidatura + verdetto + voto del Critico in evidenza */}
              <div className="flex items-center gap-2.5 flex-wrap mb-4">
                {(() => {
                  const publicState = publicApplicationState(
                    application.status,
                  );
                  const c = PUBLIC_STATE_COLORS[publicState];
                  return (
                    <span
                      className="text-[10px] font-semibold px-3 py-1 rounded-full border"
                      style={{
                        color: c,
                        borderColor: c,
                        background: `${c}18`,
                      }}
                    >
                      {publicPositionStateLabel(publicState, locale)}
                    </span>
                  );
                })()}
                {application.critic_verdict &&
                  (() => {
                    const c =
                      VERDICT_COLORS[application.critic_verdict] ??
                      "var(--color-dim)";
                    return (
                      <span
                        className="text-[10px] font-semibold px-3 py-1 rounded-full border"
                        style={{
                          color: c,
                          borderColor: c,
                          background: `${c}14`,
                        }}
                      >
                        {t("a_critic")}: {application.critic_verdict}
                      </span>
                    );
                  })()}
                {application.critic_score != null && (
                  <span className="text-[11px] text-[var(--color-muted)]">
                    {t("a_score")}:{" "}
                    <span className="font-semibold text-[var(--color-base)] tabular-nums">
                      {application.critic_score}/10
                    </span>
                  </span>
                )}
              </div>

              {/* Date + canale + round colloquio */}
              <div className="grid grid-cols-2 gap-3 mb-4">
                <InfoRow
                  label={t("a_written")}
                  value={
                    formatPositionEventStamp(application.written_at, locale) ??
                    "—"
                  }
                />
                <InfoRow
                  label={t("a_sent")}
                  value={
                    formatPositionEventStamp(application.applied_at, locale) ??
                    "—"
                  }
                />
                {application.applied_via && (
                  <InfoRow label={t("a_via")} value={application.applied_via} />
                )}
                {application.interview_round && (
                  <InfoRow
                    label={t("a_interview_round")}
                    value={`#${application.interview_round}`}
                  />
                )}
              </div>

              {/* Feedback completo del Critico (prima si vedeva solo il verdetto) */}
              {application.critic_notes && (
                <div className="mb-4 p-3 rounded-lg border border-[var(--color-border)] bg-[var(--color-panel)]">
                  <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                    {t("a_critic_feedback")}
                  </div>
                  <MarkdownLite
                    text={application.critic_notes}
                    className="text-[11px] text-[var(--color-muted)] leading-relaxed"
                  />
                </div>
              )}

              {/* Download PDF via bridge on-demand + link Drive (legacy) */}
              <div className="flex gap-3 flex-wrap">
                {cvFileName && (
                  <CvDownloadButton
                    fileName={cvFileName}
                    cloudMode={cloudMode}
                    color="var(--color-green)"
                    labels={{
                      idle: t("download_cv"),
                      preparing: t("cv_preparing"),
                      error: t("cv_dl_error"),
                      preview: t("preview_document"),
                    }}
                    previewKind="cv"
                    textName={application?.cv_path?.split("/").pop() || null}
                  />
                )}
                {clFileName && (
                  <CvDownloadButton
                    fileName={clFileName}
                    cloudMode={cloudMode}
                    color="var(--color-blue)"
                    labels={{
                      idle: t("download_cl"),
                      preparing: t("cv_preparing"),
                      error: t("cv_dl_error"),
                      preview: t("preview_document"),
                    }}
                    previewKind="letter"
                    textName={application?.cl_path?.split("/").pop() || null}
                  />
                )}
                {application.cv_drive_id && (
                  <a
                    href={`https://drive.google.com/file/d/${application.cv_drive_id}/view`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 px-3 py-2 rounded-lg border text-[11px] font-semibold no-underline transition-colors hover:bg-[var(--color-row)]"
                    style={{
                      borderColor: "var(--color-green)",
                      color: "var(--color-green)",
                    }}
                  >
                    {t("cv_drive")} <IconExternal />
                  </a>
                )}
                {application.cl_drive_id && (
                  <a
                    href={`https://drive.google.com/file/d/${application.cl_drive_id}/view`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 px-3 py-2 rounded-lg border text-[11px] font-semibold no-underline transition-colors hover:bg-[var(--color-row)]"
                    style={{
                      borderColor: "var(--color-blue)",
                      color: "var(--color-blue)",
                    }}
                  >
                    {t("cover_letter_drive")} <IconExternal />
                  </a>
                )}
              </div>
              {(cvFileName || clFileName) && cloudMode && (
                <p className="mt-2.5 text-[10px] text-[var(--color-dim)] leading-relaxed">
                  {t("cv_bridge_hint")}
                </p>
              )}

              {application.response && (
                <div className="mt-4 p-3 rounded-lg border border-[var(--color-border)] bg-[var(--color-panel)]">
                  <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-1">
                    {t("response_received")}
                  </div>
                  <p className="text-[11px] text-[var(--color-base)]">
                    {application.response}
                  </p>
                  {application.response_at && (
                    <span className="text-[10px] text-[var(--color-dim)]">
                      {application.response_at.slice(0, 10)}
                    </span>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* ── Right column ────────────────────────────────────── */}
        <div className="space-y-4">
          {/* Colonna destra: Company, poi Località (senza mappa: quella CON mappa vive in cima alla colonna
              principale), poi Analisi del team. */}
          {/* Company: chi è e di cosa si occupa (le 2 frasi dell'Analista) in cima; recensioni e reputazione
              sotto una voce chiusa di default. */}
          {company && (
            <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-4 hover:border-[var(--color-border-glow)] transition-colors">
              <div className="section-label mb-3">{t("company")}</div>
              {/* [LOGO-V/B] Il logo vive SOLO qui: grande, col nome dell'azienda accanto. */}
              <div className="flex items-center gap-3 mb-3">
                {company.logo && (
                  <Avatar
                    name={company.name}
                    src={company.logo}
                    size="lg"
                    square
                    imgFit="contain"
                    className="shrink-0"
                  />
                )}
                <div className="text-[13px] font-semibold text-[var(--color-white)] min-w-0 flex-1 break-words">
                  {company.name}
                </div>
              </div>
              {company.about?.trim() && (
                <p
                  data-testid="company-about"
                  className="mb-3 text-[12px] text-[var(--color-base)] leading-relaxed"
                >
                  {company.about.trim()}
                </p>
              )}
              <div className="space-y-2">
                {company.hq && <InfoRow label={t("c_hq")} value={company.hq} />}
                {company.sector && (
                  <InfoRow label={t("c_sector")} value={company.sector} />
                )}
                {company.size && (
                  <InfoRow label={t("c_size")} value={company.size} />
                )}
              </div>
              {(company.verdict ||
                company.glassdoor_rating ||
                company.culture_notes ||
                company.red_flags) && (
                <details
                  data-testid="company-reputation"
                  className="group mt-3 border-t border-[var(--color-border)] pt-3"
                >
                  <summary className="flex list-none cursor-pointer items-center justify-between gap-2 text-[10px] font-semibold tracking-widest uppercase text-[var(--color-dim)] hover:text-[var(--color-muted)] [&::-webkit-details-marker]:hidden">
                    <span>{t("company_reputation")}</span>
                    <svg
                      viewBox="0 0 10 6"
                      className="w-2.5 h-2.5 transition-transform group-open:rotate-180"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M1 1l4 4 4-4" />
                    </svg>
                  </summary>
                  <div className="mt-3 space-y-2">
                    {(company.verdict || company.glassdoor_rating) && (
                      <div className="flex items-center gap-3 flex-wrap">
                        {company.verdict && (
                          <span
                            className="text-[10px] font-bold px-2 py-0.5 rounded border"
                            style={{
                              color:
                                company.verdict === "GO"
                                  ? "var(--color-green)"
                                  : company.verdict === "CAUTIOUS"
                                    ? "var(--color-yellow)"
                                    : "var(--color-red)",
                              borderColor:
                                company.verdict === "GO"
                                  ? "var(--color-green)"
                                  : company.verdict === "CAUTIOUS"
                                    ? "var(--color-yellow)"
                                    : "var(--color-red)",
                            }}
                          >
                            {company.verdict}
                          </span>
                        )}
                        {company.glassdoor_rating && (
                          <span className="text-[10px] text-[var(--color-muted)]">
                            Glassdoor: {company.glassdoor_rating}/5
                          </span>
                        )}
                      </div>
                    )}
                    {company.culture_notes && (
                      <p className="text-[11px] text-[var(--color-muted)] leading-relaxed">
                        {company.culture_notes}
                      </p>
                    )}
                    {company.red_flags && (
                      <p
                        className="text-[11px] leading-relaxed"
                        style={{ color: "var(--color-red)" }}
                      >
                        <IconAlert /> {company.red_flags}
                      </p>
                    )}
                  </div>
                </details>
              )}
              {company.website && (
                <a
                  href={company.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 flex items-center gap-1 text-[10px] font-semibold text-[var(--color-blue)] hover:text-[var(--color-bright)] no-underline transition-colors"
                >
                  {t("company_website")} <IconExternal />
                </a>
              )}
            </div>
          )}

          {hasLocationCard && !mapCoords && locationCard}

          {/* Team analysis — parsing del campo notes (vedi parse-analysis) */}
          {position.notes && (
            <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg p-4 hover:border-[var(--color-border-glow)] transition-colors">
              <div className="section-label mb-3">{t("team_analysis")}</div>

              {analysis.raw ? (
                <p className="text-[11px] text-[var(--color-muted)] leading-relaxed whitespace-pre-wrap">
                  {position.notes}
                </p>
              ) : (
                <div className="space-y-4">
                  {/* Requisiti chiave estratti (seniority, esperienza, …) */}
                  {analysis.meta.length > 0 && (
                    <div>
                      <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                        {t("an_requirements")}
                      </div>
                      <div className="space-y-2">
                        {analysis.meta.map((m) => (
                          <InfoRow
                            key={m.key}
                            label={t(`meta_${m.key}`)}
                            value={vt(m.value)}
                          />
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Motivo esclusione (banner rosso) */}
                  {analysis.excluded && (
                    <div
                      className="rounded-lg border p-3"
                      style={{
                        borderColor: "var(--color-red)",
                        background:
                          "color-mix(in srgb, var(--color-red) 9%, transparent)",
                      }}
                    >
                      <div className="flex items-center gap-2 mb-1.5">
                        <span
                          className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded border shrink-0"
                          style={{
                            color: "var(--color-red)",
                            borderColor: "var(--color-red)",
                          }}
                        >
                          {analysis.excluded.tag || t("an_excluded")}
                        </span>
                        <span className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-red)]">
                          {t("an_excluded")}
                        </span>
                      </div>
                      <p className="text-[11px] text-[var(--color-base)] leading-relaxed">
                        {analysis.excluded.text}
                      </p>
                    </div>
                  )}

                  {/* Disallineamenti taggati (STACK / GEO / SENIORITY / …) */}
                  {analysis.mismatches.length > 0 && (
                    <div>
                      <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                        {t("an_mismatches")}
                      </div>
                      {/* Ogni disallineamento è un blocco: il badge (GEO / DOMAIN / …) in una riga di
                          intestazione, il testo sotto a tutta larghezza. */}
                      <ul className="space-y-3">
                        {analysis.mismatches.map((mm, i) => (
                          <li
                            key={i}
                            data-testid="mismatch"
                            className="rounded-lg border border-[var(--color-border)] bg-[var(--color-panel)] p-3"
                          >
                            {mm.tag && (
                              <div
                                data-testid="mismatch-head"
                                className="mb-1.5 flex items-center gap-2"
                              >
                                <span
                                  className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded border"
                                  style={{
                                    color: tagColor(mm.tag),
                                    borderColor: tagColor(mm.tag),
                                  }}
                                >
                                  {mm.tag}
                                </span>
                              </div>
                            )}
                            <p className="w-full text-[11px] text-[var(--color-muted)] leading-relaxed break-words">
                              {mm.text}
                            </p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Prosa libera residua */}
                  {analysis.prose && (
                    <div>
                      <div className="text-[9.5px] font-semibold tracking-widest uppercase text-[var(--color-dim)] mb-2">
                        {t("an_notes")}
                      </div>
                      <MarkdownLite
                        text={analysis.prose}
                        className="text-[11px] text-[var(--color-muted)] leading-relaxed"
                      />
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Coda: la candidatura autorizzata e prev/next ripetuto. «Feedback e richieste» sta nella
          Panoramica sotto i giudizi, «Annuncio originale» in fondo al riquadro della descrizione. */}
      <div className="mt-6 space-y-4">
        {applyLegacyId != null && applyState.kind !== "hidden" && (
          <ApplyRequestButton
            legacyId={applyLegacyId}
            state={applyState}
            linkedin={isLinkedInAddress(position.url)}
            twoStep={isCloudDeploy()}
            authorisedBy={data.position.apply_requested_by ?? null}
            webSentAt={webSentAt}
          />
        )}
        <PrevNextNav id={position.id} />
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline gap-2 min-w-0">
      <span className="text-[10px] text-[var(--color-dim)] shrink-0">
        {label}
      </span>
      <span className="text-[11px] text-[var(--color-base)] min-w-0 break-words">
        {value}
      </span>
    </div>
  );
}
