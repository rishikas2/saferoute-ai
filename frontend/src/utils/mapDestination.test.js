import { describe, it, expect } from "vitest";

import {
  createMapDestination
} from "./mapDestination";


describe("Map destination selection", () => {

  it("creates a valid destination", () => {

    const result = createMapDestination(
      12.82367,
      80.04440
    );

    expect(result.latitude).toBeCloseTo(12.82367);
    expect(result.longitude).toBeCloseTo(80.04440);
    expect(result.type).toBe("manual");
    expect(result.id).toBeTruthy();
    expect(result.display_name).toBeTruthy();

  });

  it("rejects invalid latitude", () => {

    expect(() =>
      createMapDestination(100, 80)
    ).toThrow();

  });

  it("rejects non-finite coordinates", () => {

    expect(() =>
      createMapDestination(NaN, 80)
    ).toThrow();

  });

  it("normalizes wrapped longitude", () => {

    const result = createMapDestination(12, 440);

    expect(result.longitude).toBe(80);

  });

});
