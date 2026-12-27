import {
  describe,
  it,
  expect,
  vi,
  afterEach
} from "vitest";

import {
  distanceBetween,
  resolveConfirmedPin
} from "./locationSelection";

import {
  addRecentDestination,
  START_HISTORY_KEY,
  DESTINATION_HISTORY_KEY
} from "./recentDestinations";


afterEach(() => vi.unstubAllGlobals());


describe("Location selection", () => {

  const seed = {
    latitude: 12.82,
    longitude: 80.04,
    name: "College"
  };


  it("preserves the searched location name", async () => {

    const fetchMock = vi.fn();

    vi.stubGlobal("fetch", fetchMock);

    const result = await resolveConfirmedPin({
      ...seed,
      kind: "start",
      seed
    });

    expect(result.name).toBe("College");

    expect(fetchMock).not.toHaveBeenCalled();

  });


  it("preserves adjusted coordinates", async () => {

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({

      ok: true,

      json: async () => ({
        name: "College Road"
      })

    }));

    const result = await resolveConfirmedPin({
      latitude: 12.821,
      longitude: 80.04,
      kind: "start",
      seed
    });

    expect(result.name).toBe("Near College Road");

    expect(result.latitude).toBe(12.821);

  });


  it("supports custom names", async () => {

    const result = await resolveConfirmedPin({
      ...seed,
      customName: "Main gate",
      kind: "start"
    });

    expect(result.name).toBe("Main gate");

  });


  it("handles unavailable local naming", async () => {

    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(
        new Error("Offline")
      )
    );

    const result = await resolveConfirmedPin({
      latitude: 20,
      longitude: 85,
      kind: "destination"
    });

    expect(result.name).toBe("Pinned destination");

    expect(result.latitude).toBe(20);

  });


  it("maintains separate histories and three records", () => {

    expect(START_HISTORY_KEY).not.toBe(
      DESTINATION_HISTORY_KEY
    );

    const places = [1, 2, 3, 4].map(latitude => ({
      latitude,
      longitude: 80,
      name: String(latitude)
    }));

    const recent = places.reduce(
      addRecentDestination,
      []
    );

    expect(recent.map(p => p.name)).toEqual([
      "4", "3", "2"
    ]);

    expect(
      addRecentDestination(recent, places[2])
        .map(p => p.name)
    ).toEqual(["3", "4", "2"]);

  });


  it("measures identical coordinates correctly", () => {

    expect(distanceBetween(seed, seed)).toBe(0);

  });

});
