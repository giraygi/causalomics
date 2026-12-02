import { describe, expect, it } from "vitest";
import { divergingColor } from "./color";

describe("divergingColor", () => {
  it("is neutral at zero and saturates symmetrically", () => {
    expect(divergingColor(0, 2)).toBe("rgb(247, 247, 247)");
    expect(divergingColor(2, 2)).toBe(divergingColor(99, 2));
    expect(divergingColor(-2, 2)).toBe(divergingColor(-99, 2));
  });

  it("uses red for up, blue for down", () => {
    const [r1, , b1] = divergingColor(2, 2).match(/\d+/g)!.map(Number);
    const [r2, , b2] = divergingColor(-2, 2).match(/\d+/g)!.map(Number);
    expect(r1).toBeGreaterThan(b1);
    expect(b2).toBeGreaterThan(r2);
  });

  it("does not divide by zero when all fold changes are zero", () => {
    expect(divergingColor(1, 0)).toBe("rgb(247, 247, 247)");
  });
});
