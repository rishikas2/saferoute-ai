import { test, expect } from "vitest";

import {
  createGeodesicCircle,
  createLocationAccuracyData
} from "../src/utils/geo";

const latitude = 22.5726;
const longitude = 88.3639;

const position = [latitude, longitude];


function distanceInMetres(lat1, lon1, lat2, lon2) {

  const rad = (value) => value * Math.PI / 180;

  const dLat = rad(lat2 - lat1);
  const dLon = rad(lon2 - lon1);

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(lat1)) *
    Math.cos(rad(lat2)) *
    Math.sin(dLon / 2) ** 2;

  const safeA = Math.max(0, Math.min(1, a));

  return 6371008.8 * 2 * Math.atan2(
    Math.sqrt(safeA),
    Math.sqrt(1 - safeA)
  );
}


test("Generate a valid GeoJSON polygon", () => {

  const circle = createGeodesicCircle(
    latitude,
    longitude,
    141
  );

  expect(circle.type).toBe("Feature");
  expect(circle.geometry.type).toBe("Polygon");
  expect(circle.properties.radius_m).toBe(141);
});


test("Generate 64 boundary points and polygon closure", () => {

  const circle = createGeodesicCircle(
    latitude,
    longitude,
    141
  );

  const ring = circle.geometry.coordinates[0];

  expect(ring).toHaveLength(65);
  expect(ring[0]).toEqual(ring[64]);
});


test("Boundary points match the requested radius", () => {

  const circle = createGeodesicCircle(
    latitude,
    longitude,
    141
  );

  for (const [lon, lat] of circle.geometry.coordinates[0]) {

    const distance = distanceInMetres(
      latitude,
      longitude,
      lat,
      lon
    );

    expect(Math.abs(distance - 141)).toBeLessThan(0.01);
  }
});


test("Support small smartphone accuracy radius", () => {

  const circle = createGeodesicCircle(
    latitude,
    longitude,
    5
  );

  for (const [lon, lat] of circle.geometry.coordinates[0]) {

    expect(Math.abs(
      distanceInMetres(latitude, longitude, lat, lon) - 5
    )).toBeLessThan(0.01);
  }
});


test("Reject invalid radius", () => {

  for (const radius of [-10, 0, NaN, Infinity, null]) {

    expect(
      createGeodesicCircle(latitude, longitude, radius)
    ).toBeNull();
  }
});


test("Reject invalid geographical coordinates", () => {

  expect(
    createGeodesicCircle(100, longitude, 20)
  ).toBeNull();

  expect(
    createGeodesicCircle(latitude, 200, 20)
  ).toBeNull();
});


test("Display circle for valid GPS location", () => {

  const data = createLocationAccuracyData(
    position,
    141,
    true,
    false
  );

  expect(data.features).toHaveLength(1);
});


test("Hide circle when GPS location expires", () => {

  const data = createLocationAccuracyData(
    position,
    141,
    false,
    false
  );

  expect(data.features).toHaveLength(0);
});


test("Hide circle for manual starting point", () => {

  const data = createLocationAccuracyData(
    position,
    null,
    true,
    true
  );

  expect(data.features).toHaveLength(0);
});
