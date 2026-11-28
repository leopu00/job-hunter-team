import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { pickUsage } from "../../lib/existing-team-agents";
import { AGENTS_PANEL_TEXT } from "./AgentsPanel.i18n";
import { piCost, UsageShort } from "./AgentUsage";
import AgentStatusBar from "./AgentStatusBar";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));

describe("pi spending already counted by the meter", () => {
  it("keeps the native value and its window, including an observed zero", () => {
    expect(pickUsage({ piCostUsd: 0.125, piCostAt: 100, piCostHours: 5 })).toMatchObject({
      piCostUsd: 0.125, piCostAt: 100000, piCostHours: 5,
    });
    expect(pickUsage({ piCostUsd: 0, piCostAt: 100, piCostHours: 5 }).piCostUsd).toBe(0);
    for (const bad of [-1, Number.NaN, "0.5", true, null]) {
      expect(pickUsage({ piCostUsd: bad, piCostAt: 100, piCostHours: 5 }).piCostUsd).toBeUndefined();
    }
    expect(pickUsage({ piCostUsd: 1 }).piCostUsd).toBeUndefined();
  });

  it("shows dollars apart from tokens in both the list and the agent detail", () => {
    const t = AGENTS_PANEL_TEXT.en;
    const usage = pickUsage({ piCostUsd: 0.125, piCostAt: 100, piCostHours: 5, tokensHour: 1234 });
    render(<><UsageShort t={t} usage={usage} /><AgentStatusBar t={t} identity={null} identityText="" usage={usage} /></>);
    expect(screen.getByTestId("panel-pi-cost").textContent).toContain("USD");
    expect(screen.getByTestId("bar-pi-cost").textContent).toContain("5 h");
    expect(usage.tokensHour).toBe(1234);
  });

  it("never invents spending for an agent without a snapshot, in all seven languages", () => {
    for (const t of Object.values(AGENTS_PANEL_TEXT)) {
      expect(piCost(t, pickUsage(null))).toBeNull();
      expect(piCost(t, pickUsage({ piCostUsd: 0, piCostAt: 100, piCostHours: 5 }))).toContain("USD");
    }
  });
});
