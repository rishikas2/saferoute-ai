export const SEARCH_CONFIG = Object.freeze({
  minLength: 3,
  maxLength: 150
});


export function normalizeDestinationQuery(query) {
  return typeof query === "string"
    ? query.trim()
    : "";
}


export function validateDestinationQuery(query) {
  const normalized = normalizeDestinationQuery(query);

  const length = Array.from(normalized).length;

  if (length < SEARCH_CONFIG.minLength) {
    return "Enter at least three characters.";
  }

  if (length > SEARCH_CONFIG.maxLength) {
    return "Destination search cannot exceed 150 characters.";
  }

  return "";
}


export function isValidDestination(destination) {
  if (!destination || typeof destination !== "object") {
    return false;
  }

  const validId =
    (
      typeof destination.id === "string" &&
      destination.id.trim().length > 0
    ) ||
    Number.isSafeInteger(destination.id);

  return (
    validId &&
    typeof destination.name === "string" &&
    destination.name.trim().length > 0 &&
    typeof destination.display_name === "string" &&
    destination.display_name.trim().length > 0 &&
    Number.isFinite(destination.latitude) &&
    Number.isFinite(destination.longitude) &&
    destination.latitude >= -90 &&
    destination.latitude <= 90 &&
    destination.longitude >= -180 &&
    destination.longitude <= 180
  );
}


export function validateSearchResults(data) {
  if (!data || !Array.isArray(data.results)) {
    throw new Error("Invalid response from destination search service.");
  }

  const seen = new Set();

  const results = data.results.filter((destination) => {
    if (!isValidDestination(destination)) {
      return false;
    }

    const id = String(destination.id);

    if (seen.has(id)) {
      return false;
    }

    seen.add(id);

    return true;
  });

  if (data.results.length > 0 && results.length === 0) {
    throw new Error(
      "The search service returned invalid destination information."
    );
  }

  return results;
}
