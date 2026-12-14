import { describe, expect, it } from "vitest";
import { AutoApplySchema } from "../../../shared/config/schema.js";

// Absent is 10 a day, and the gate decides it (DEFAULT_MAX_PER_DAY in
// shared/skills/apply_gate.py): the schema writes nothing back, so the file says
// only what the user chose. Null is no cap and stays null; a positive integer is
// that cap, however large.
describe("applications.auto_apply.max_per_day", () => {
  it("is left absent: the default is of the gate, not written in the file", () => {
    const parsed = AutoApplySchema.parse({ enabled: true });
    expect(parsed.max_per_day).toBeUndefined();
  });

  it("accepts null as no cap and a positive integer as a cap", () => {
    expect(
      AutoApplySchema.parse({ enabled: true, max_per_day: null }).max_per_day,
    ).toBeNull();
    expect(
      AutoApplySchema.parse({ enabled: true, max_per_day: 5 }).max_per_day,
    ).toBe(5);
    expect(
      AutoApplySchema.parse({ enabled: true, max_per_day: 1000 }).max_per_day,
    ).toBe(1000);
  });

  it.each([0, -1, 1.5, "abc", "3", true])("refuses %p", (value) => {
    expect(
      AutoApplySchema.safeParse({ enabled: true, max_per_day: value }).success,
    ).toBe(false);
  });
});
