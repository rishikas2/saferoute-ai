import { test, expect } from "vitest";

import {
  normalizeDestinationQuery,
  validateDestinationQuery,
  isValidDestination,
  validateSearchResults
} from "../src/utils/destination";


const destination = {
  id: 12345,
  name: "Victoria Memorial",
  display_name: "Victoria Memorial, Kolkata",
  latitude: 22.5449558,
  longitude: 88.3425545
};


test("Normalize search query", () => {
  expect(
    normalizeDestinationQuery("  Victoria Memorial  ")
  ).toBe("Victoria Memorial");
});


test("Validate minimum and maximum query length", () => {
  expect(validateDestinationQuery("ab")).not.toBe("");
  expect(validateDestinationQuery("a".repeat(151))).not.toBe("");
  expect(validateDestinationQuery("a".repeat(150))).toBe("");
  expect(validateDestinationQuery("Kolkata")).toBe("");
});


test("Accept valid destination coordinates", () => {
  expect(isValidDestination(destination)).toBe(true);
});


test("Reject invalid destination information", () => {

  const invalid = [
    null,
    { ...destination, latitude: 100 },
    { ...destination, longitude: 200 },
    { ...destination, latitude: NaN },
    { ...destination, longitude: Infinity },
    { ...destination, name: "" },
    { ...destination, id: null }
  ];

  for (const item of invalid) {
    expect(isValidDestination(item)).toBe(false);
  }
});


test("Filter invalid and duplicate results", () => {

  const results = validateSearchResults({
    results: [
      destination,
      destination,
      { ...destination, latitude: 100 }
    ]
  });

  expect(results).toEqual([destination]);
});


test("Handle empty and malformed provider responses", () => {

  expect(validateSearchResults({
    results: []
  })).toEqual([]);

  expect(() => validateSearchResults(null)).toThrow();

  expect(() => validateSearchResults({
    results: "invalid"
  })).toThrow();

  expect(() => validateSearchResults({
    results: [{ latitude: 100 }]
  })).toThrow();
});
