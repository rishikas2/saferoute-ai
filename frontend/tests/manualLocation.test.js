// @vitest-environment jsdom

import { test, expect, vi, afterEach } from "vitest";

import {
  renderHook,
  act,
  cleanup
} from "@testing-library/react";

import useGeolocation from "../src/hooks/useGeolocation";

import {
  isUsableStartLocation,
  LOCATION_CONFIG
} from "../src/utils/location";


afterEach(() => {
  cleanup();
  vi.useRealTimers();
});


test("Accept manually selected starting point", () => {

  const { result } = renderHook(() => useGeolocation());

  act(() => {
    result.current.setManualLocation(22.55, 88.35);
  });

  expect(result.current.located).toBe(true);
  expect(result.current.location.source).toBe("manual");
  expect(result.current.position).toEqual([22.55, 88.35]);
});


test("Manual location has no fabricated accuracy", () => {

  const { result } = renderHook(() => useGeolocation());

  act(() => {
    result.current.setManualLocation(22.55, 88.35);
  });

  expect(result.current.location.accuracy).toBeNull();
  expect(result.current.lowAccuracy).toBe(false);
});


test("Reject invalid manual starting point", () => {

  const { result } = renderHook(() => useGeolocation());

  act(() => {
    result.current.setManualLocation(100, 200);
  });

  expect(result.current.located).toBe(false);
});


test("Manual location does not expire like GPS", () => {

  vi.useFakeTimers();

  const onExpire = vi.fn();

  const { result } = renderHook(
    () => useGeolocation(onExpire)
  );

  act(() => {
    result.current.setManualLocation(22.55, 88.35);
  });

  act(() => {
    vi.advanceTimersByTime(
      LOCATION_CONFIG.maxLocationAge + 1000
    );
  });

  expect(result.current.located).toBe(true);
  expect(onExpire).not.toHaveBeenCalled();

  expect(
    isUsableStartLocation(result.current.location)
  ).toBe(true);
});
