export function createMapDestination(latitude, longitude) {

  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    Math.abs(latitude) > 90
  ) {
    throw new Error("Invalid destination coordinates");
  }

  const normalizedLongitude =
    ((longitude + 180) % 360 + 360) % 360 - 180;

  const label =
    `${latitude.toFixed(6)}, ${normalizedLongitude.toFixed(6)}`;

  return {
    id: `map:${label}`,
    name: "Selected map destination",
    display_name: `Map location (${label})`,
    latitude,
    longitude: normalizedLongitude,
    type: "manual"
  };
}
