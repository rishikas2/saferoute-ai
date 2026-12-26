import { describe, test, expect } from "vitest";
import {
  classifyLocationAccuracy
} from "../src/utils/location";


describe("GPS accuracy classification", () => {

  test.each([
    [0, "excellent"],
    [5, "excellent"],
    [10, "excellent"],
    [11, "good"],
    [30, "good"],
    [31, "moderate"],
    [100, "moderate"],
    [101, "poor"],
    [212, "poor"],
    [300, "poor"],
    [301, "very-poor"],
    [-1, "unknown"],
    [NaN, "unknown"],
    [Infinity, "unknown"],
    [undefined, "unknown"]
  ])("Classify accuracy %s as %s", (accuracy, expected) => {

    expect(
      classifyLocationAccuracy(accuracy).level
    ).toBe(expected);

  });
});
