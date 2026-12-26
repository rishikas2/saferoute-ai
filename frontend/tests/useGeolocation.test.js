// @vitest-environment jsdom

import {
  beforeEach,
  afterEach,
  describe,
  expect,
  test,
  vi
} from "vitest";

import {
  renderHook,
  act,
  cleanup
} from "@testing-library/react";

import useGeolocation from "../src/hooks/useGeolocation";
import { LOCATION_CONFIG } from "../src/utils/location";


describe("Multi-sample geolocation", () => {

  let watchPosition;
  let clearWatch;
  let originalGeolocation;

  function sample(accuracy = 20) {
    return {
      coords: {
        latitude: 22.5726,
        longitude: 88.3639,
        accuracy
      },
      timestamp: Date.now()
    };
  }

  function start(result) {
    act(() => result.current.locate());
  }

  function deliver(accuracy, requestIndex = 0) {
    act(() => {
      watchPosition.mock.calls[requestIndex][0](
        sample(accuracy)
      );
    });
  }

  function deadline() {
    act(() => {
      vi.advanceTimersByTime(
        LOCATION_CONFIG.acquisitionTimeout
      );
    });
  }

  beforeEach(() => {

    vi.useFakeTimers();
    vi.stubGlobal("isSecureContext", true);

    let nextId = 0;

    watchPosition = vi.fn(() => ++nextId);
    clearWatch = vi.fn();

    originalGeolocation = Object.getOwnPropertyDescriptor(
      navigator,
      "geolocation"
    );

    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: { watchPosition, clearWatch }
    });
  });

  afterEach(() => {

    cleanup();

    if (originalGeolocation) {
      Object.defineProperty(
        navigator,
        "geolocation",
        originalGeolocation
      );
    } else {
      delete navigator.geolocation;
    }

    vi.unstubAllGlobals();
    vi.useRealTimers();
  });


  test("Default coordinates are not a GPS fix", () => {

    const { result } = renderHook(() => useGeolocation());

    expect(result.current.located).toBe(false);
    expect(result.current.location).toBeNull();
  });


  test("Accept target accuracy immediately", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(5);

    expect(result.current.located).toBe(true);
    expect(result.current.location.accuracy).toBe(5);
    expect(result.current.loading).toBe(false);
    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Wait for improved readings", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(212);

    expect(result.current.loading).toBe(true);
    expect(result.current.located).toBe(false);
    expect(result.current.acquisitionAccuracy).toBe(212);

    deliver(20);

    expect(result.current.location.accuracy).toBe(20);
    expect(result.current.loading).toBe(false);
  });


  test("Retain the best reading until deadline", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);

    deliver(212);
    deliver(150);
    deliver(190);

    expect(result.current.acquisitionAccuracy).toBe(150);

    deadline();

    expect(result.current.location.accuracy).toBe(150);
    expect(result.current.lowAccuracy).toBe(true);
    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Timeout without a valid reading", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deadline();

    expect(result.current.located).toBe(false);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toContain(`${LOCATION_CONFIG.acquisitionTimeout / 1000} seconds`);
    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Permission denial stops acquisition", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);

    act(() => {
      watchPosition.mock.calls[0][1]({ code: 1 });
    });

    expect(result.current.located).toBe(false);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toContain("permission denied");
    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Transient provider failure allows recovery", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);

    act(() => {
      watchPosition.mock.calls[0][1]({ code: 2 });
    });

    expect(result.current.loading).toBe(true);

    deliver(15);

    expect(result.current.location.accuracy).toBe(15);
    expect(result.current.error).toBe("");
  });


  test("Invalid samples are ignored", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(-10);

    expect(result.current.acquisitionAccuracy).toBeNull();

    deliver(25);

    expect(result.current.location.accuracy).toBe(25);
  });


  test("Expired locations are invalidated", () => {

    const onExpire = vi.fn();

    const { result } = renderHook(
      () => useGeolocation(onExpire)
    );

    start(result);
    deliver(20);

    act(() => {
      vi.advanceTimersByTime(
        LOCATION_CONFIG.maxLocationAge + 2
      );
    });

    expect(result.current.location).toBeNull();
    expect(result.current.located).toBe(false);
    expect(onExpire).toHaveBeenCalledTimes(1);
  });


  test("Ignore callbacks from previous requests", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    start(result);

    deliver(5, 1);
    deliver(1, 0);

    expect(result.current.location.accuracy).toBe(5);
    expect(clearWatch).toHaveBeenCalledWith(1);
    expect(clearWatch).toHaveBeenCalledWith(2);
  });


  test("Failed refresh invalidates previous location", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(20);

    start(result);
    deadline();

    expect(result.current.location).toBeNull();
    expect(result.current.located).toBe(false);
  });


  test("Unmount stops active location monitoring", () => {

    const { result, unmount } = renderHook(
      () => useGeolocation()
    );

    start(result);
    unmount();

    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Accept best reading before deadline", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);

    deliver(212);
    deliver(141);
    deliver(180);

    act(() => {
      result.current.acceptEstimatedLocation();
    });

    expect(result.current.located).toBe(true);
    expect(result.current.loading).toBe(false);
    expect(result.current.location.accuracy).toBe(141);
    expect(result.current.lowAccuracy).toBe(true);
    expect(clearWatch).toHaveBeenCalledWith(1);
  });


  test("Cannot accept location before a valid reading", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);

    act(() => {
      expect(
        result.current.acceptEstimatedLocation()
      ).toBe(false);
    });

    expect(result.current.located).toBe(false);
    expect(result.current.loading).toBe(true);
  });


  test("Ignore later readings after early acceptance", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(141);

    act(() => {
      result.current.acceptEstimatedLocation();
    });

    deliver(5);

    expect(result.current.location.accuracy).toBe(141);
    expect(result.current.loading).toBe(false);
  });


  test("Early acceptance cancels acquisition deadline", () => {

    const { result } = renderHook(() => useGeolocation());

    start(result);
    deliver(141);

    act(() => {
      result.current.acceptEstimatedLocation();
    });

    deadline();

    expect(result.current.location.accuracy).toBe(141);
    expect(result.current.error).toBe("");
    expect(clearWatch).toHaveBeenCalledTimes(1);
  });

});
