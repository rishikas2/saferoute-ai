export const DESTINATION_HISTORY_KEY =
  "saferoute.recentDestinations.v1";

export const START_HISTORY_KEY =
  "saferoute.recentStarts.v1";


function isValidDestination(destination) {

  return Boolean(
    destination &&
    Number.isFinite(destination.latitude) &&
    Number.isFinite(destination.longitude) &&
    Math.abs(destination.latitude) <= 90 &&
    Math.abs(destination.longitude) <= 180
  );

}


export function destinationLabel(destination) {

  return (
    destination.name ||
    destination.display_name?.split(",")[0] ||
    "Unnamed location"
  );

}


export function readRecentDestinations(
  key = DESTINATION_HISTORY_KEY
) {

  try {

    const data = JSON.parse(
      localStorage.getItem(key) || "[]"
    );

    return Array.isArray(data)
      ? data.filter(isValidDestination).slice(0, 3)
      : [];

  } catch {

    return [];

  }

}


export function saveRecentDestinations(
  destinations,
  key = DESTINATION_HISTORY_KEY
) {

  try {

    if (!destinations.length) {

      localStorage.removeItem(key);

    } else {

      localStorage.setItem(
        key,
        JSON.stringify(destinations.slice(0, 3))
      );

    }

  } catch {

    // Browser storage may be unavailable.

  }

}


export function addRecentDestination(
  previous,
  destination
) {

  if (!isValidDestination(destination)) {
    return previous;
  }

  const remaining = previous.filter(item =>

    !(
      Math.abs(
        item.latitude - destination.latitude
      ) < 0.000001 &&

      Math.abs(
        item.longitude - destination.longitude
      ) < 0.000001
    )

  );

  return [
    {
      ...destination,
      name: destinationLabel(destination)
    },
    ...remaining
  ].slice(0, 3);

}
