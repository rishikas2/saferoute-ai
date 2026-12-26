const EARTH_RADIUS_M = 6371008.8;

const toRadians = (degrees) =>
  degrees * Math.PI / 180;

const toDegrees = (radians) =>
  radians * 180 / Math.PI;


export function createGeodesicCircle(
  latitude,
  longitude,
  radius,
  segments = 64
) {

  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    !Number.isFinite(radius) ||
    latitude < -90 ||
    latitude > 90 ||
    longitude < -180 ||
    longitude > 180 ||
    radius <= 0 ||
    radius >= Math.PI * EARTH_RADIUS_M ||
    !Number.isInteger(segments) ||
    segments < 8 ||
    segments > 360
  ) {
    return null;
  }

  const phi1 = toRadians(latitude);
  const lambda1 = toRadians(longitude);
  const delta = radius / EARTH_RADIUS_M;

  const coordinates = [];

  for (let i = 0; i < segments; i += 1) {

    const bearing = -2 * Math.PI * i / segments;

    const sinPhi2 =
      Math.sin(phi1) * Math.cos(delta) +
      Math.cos(phi1) * Math.sin(delta) *
      Math.cos(bearing);

    const phi2 = Math.asin(
      Math.max(-1, Math.min(1, sinPhi2))
    );

    const lambda2 = lambda1 + Math.atan2(
      Math.sin(bearing) *
        Math.sin(delta) *
        Math.cos(phi1),

      Math.cos(delta) -
        Math.sin(phi1) * Math.sin(phi2)
    );

    const lat = toDegrees(phi2);
    const lon = toDegrees(lambda2);

    // Supported geographical region for the current map.
    if (
      Math.abs(lat) > 85.05112878 ||
      Math.abs(lon) > 180
    ) {
      return null;
    }

    coordinates.push([lon, lat]);
  }

  coordinates.push([...coordinates[0]]);

  return {
    type: "Feature",
    properties: {
      radius_m: radius
    },
    geometry: {
      type: "Polygon",
      coordinates: [coordinates]
    }
  };
}


export function createLocationAccuracyData(
  position,
  accuracy,
  located,
  manualStart
) {

  const featureCollection = {
    type: "FeatureCollection",
    features: []
  };

  if (
    !located ||
    manualStart ||
    !Array.isArray(position) ||
    position.length !== 2
  ) {
    return featureCollection;
  }

  const circle = createGeodesicCircle(
    position[0],
    position[1],
    accuracy
  );

  if (circle) {
    featureCollection.features.push(circle);
  }

  return featureCollection;
}
