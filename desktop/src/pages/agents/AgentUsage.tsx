import { appLocale } from "../../lib/app-locale";
import type { AgentUsage } from "../../lib/existing-team-agents";
import type { AgentsPanelText } from "./AgentsPanel.i18n";

/**
 * An agent's health in small: how full its context is and its tokens of the
 * last hour. Short numbers in the list and in the bar, the whole sentences on hover. What the team does not say is «?» / «non so», never 0: a zero is
 * shown only when it was read.
 */

/** A context this full is close to being compacted or cut: it is shown in amber. */
export const CONTEXT_HIGH_PCT = 80;

function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}

/** 12345 → «12K» where the language shortens thousands, the whole number where it does not. */
export function compactCount(value: number, locale = appLocale()): string {
  return new Intl.NumberFormat(locale, { notation: "compact", maximumFractionDigits: 1 }).format(value);
}

function fullCount(value: number, locale = appLocale()): string {
  return new Intl.NumberFormat(locale).format(value);
}

function when(at: number): string {
  return new Date(at).toLocaleTimeString(appLocale(), { timeStyle: "short" });
}

function pct(value: number): string {
  return String(Math.round(value));
}

/** The existing meter's dollars, never a sum with account-quota percentages. */
export function piCost(t: AgentsPanelText, usage: AgentUsage): string | null {
  return usage.piCostUsd !== undefined && usage.piCostHours !== undefined
    ? fill(t.usagePiCost, { usd: new Intl.NumberFormat(appLocale(), { minimumFractionDigits: 2, maximumFractionDigits: 4 }).format(usage.piCostUsd), hours: usage.piCostHours })
    : null;
}

/** The two short pieces of the list's row: context, then tokens of the hour. */
export function usageShort(t: AgentsPanelText, usage: AgentUsage): [string, string] {
  const context =
    usage.contextPct !== null
      ? fill(t.usageContextShort, { pct: pct(usage.contextPct) })
      : usage.contextTokens !== null
        ? fill(t.usageContextTokensShort, { tokens: compactCount(usage.contextTokens) })
        : t.usageContextUnknownShort;
  const hour = usage.tokensHour !== null ? fill(t.usageHourShort, { tokens: compactCount(usage.tokensHour) }) : t.usageHourUnknownShort;
  return [context, hour];
}

/** The whole sentences, for the detail and the tooltip. */
export function usageLong(t: AgentsPanelText, usage: AgentUsage): [string, string] {
  let context: string;
  if (usage.contextPct !== null && usage.contextTokens !== null && usage.contextWindow !== null) {
    context = fill(t.usageContext, { pct: pct(usage.contextPct), tokens: fullCount(usage.contextTokens), window: fullCount(usage.contextWindow) });
  } else if (usage.contextPct !== null) {
    context = fill(t.usageContextPct, { pct: pct(usage.contextPct) });
  } else if (usage.contextTokens !== null) {
    context = fill(t.usageContextTokens, { tokens: fullCount(usage.contextTokens) });
  } else {
    context = t.usageContextUnknown;
  }
  if (usage.contextAt !== null && (usage.contextPct !== null || usage.contextTokens !== null)) {
    context += ` (${fill(t.usageReadAt, { time: when(usage.contextAt) })})`;
  }
  const hour =
    usage.tokensHour !== null
      ? `${fill(t.usageHour, { tokens: fullCount(usage.tokensHour) })}${usage.tokensAt !== null ? ` (${fill(t.usageCountedAt, { time: when(usage.tokensAt) })})` : ""}`
      : t.usageHourUnknown;
  return [context, hour];
}

/** The whole sentences, one per line, for a tooltip and a screen reader. */
export function usageTooltip(t: AgentsPanelText, usage: AgentUsage): string {
  const lines = usageLong(t, usage);
  const unknown = usage.contextPct === null || usage.tokensHour === null;
  return [...lines, ...(piCost(t, usage) ? [piCost(t, usage)!] : []), ...(usage.tokensHour !== null ? [t.usageHowCounted] : []), ...(unknown ? [t.usageUnknownWhy] : [])].join("\n");
}

export const contextHigh = (usage: AgentUsage) => usage.contextPct !== null && usage.contextPct >= CONTEXT_HIGH_PCT;

/** Under the state, in the list's row. */
export function UsageShort({ t, usage }: { t: AgentsPanelText; usage: AgentUsage }) {
  const [context, hour] = usageShort(t, usage);
  return (
    // each piece stays whole: a narrow row breaks between the two, never inside a number
    <span data-testid="panel-usage-short" className="block tabular-nums" title={usageTooltip(t, usage)}>
      <span className="whitespace-nowrap">
        <span style={{ color: contextHigh(usage) ? "var(--color-yellow)" : undefined }}>{context}</span> ·
      </span>{" "}
      <span className="whitespace-nowrap">{hour}</span>
      {piCost(t, usage) && <span className="block" data-testid="panel-pi-cost">{piCost(t, usage)}</span>}
    </span>
  );
}
