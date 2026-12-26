import { test } from "vitest";
import assert from "node:assert/strict";

import {
  normalizeLocation,
  isValidLocation,
  isLocationFresh,
  hasLowAccuracy,
  getLocationErrorMessage
} from "../src/utils/location.js";

const now = Date.now();

const validLocation = {
  latitude: 22.5726,
  longitude: 88.3639,
  accuracy: 20,
  timestamp: now
};

test("Normalize browser location", () => {
  const result = normalizeLocation({
    coords: {
      latitude: 22.5726,
      longitude: 88.3639,
      accuracy: 20
    },
    timestamp: now
  });

  assert.deepEqual(result, validLocation);
});

test("Accept valid location", () => {
  assert.equal(isValidLocation(validLocation), true);
});

test("Reject missing location", () => {
  assert.equal(isValidLocation(null), false);
});

test("Reject invalid latitude", () => {
  assert.equal(
    isValidLocation({
      ...validLocation,
      latitude: 100
    }),
    false
  );
});

test("Reject invalid longitude", () => {
  assert.equal(
    isValidLocation({
      ...validLocation,
      longitude: 200
    }),
    false
  );
});

test("Reject non-finite coordinates", () => {
  assert.equal(
    isValidLocation({
      ...validLocation,
      latitude: NaN
    }),
    false
  );
});

test("Reject invalid accuracy", () => {
  assert.equal(
    isValidLocation({
      ...validLocation,
      accuracy: -10
    }),
    false
  );
});

test("Accept fresh location", () => {
  assert.equal(isLocationFresh(validLocation, now), true);
});

test("Reject outdated location", () => {
  assert.equal(
    isLocationFresh({
      ...validLocation,
      timestamp: now - 180000
    }, now),
    false
  );
});

test("Reject future timestamp", () => {
  assert.equal(
    isLocationFresh({
      ...validLocation,
      timestamp: now + 1000
    }, now),
    false
  );
});

test("Recognize acceptable accuracy", () => {
  assert.equal(hasLowAccuracy(validLocation), false);
});

test("Detect low location accuracy", () => {
  assert.equal(
    hasLowAccuracy({
      ...validLocation,
      accuracy: 250
    }),
    true
  );
});

test("Handle permission denied", () => {
  assert.match(
    getLocationErrorMessage({ code: 1 }),
    /permission denied/
  );
});

test("Handle unavailable location", () => {
  assert.match(
    getLocationErrorMessage({ code: 2 }),
    /unavailable/
  );
});

test("Handle location timeout", () => {
  assert.match(
    getLocationErrorMessage({ code: 3 }),
    /timed out/
  );
});
