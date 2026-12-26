export const LOCATION_CONFIG = Object.freeze({
  timeout: 8000,
  acquisitionTimeout: 8000,
  targetAccuracy: 30,
  maximumAge: 0,
  enableHighAccuracy: true,
  maxLocationAge: 120000,
  lowAccuracyThreshold: 100
});

export function normalizeLocation(position) {
  const { latitude, longitude, accuracy } = position.coords;

  return {
    latitude,
    longitude,
    accuracy,
    timestamp: position.timestamp
  };
}

export function isValidLocation(location) {
  if (!location) return false;

  const {
    latitude,
    longitude,
    accuracy,
    timestamp
  } = location;

  return (
    Number.isFinite(latitude) &&
    Number.isFinite(longitude) &&
    Number.isFinite(accuracy) &&
    Number.isFinite(timestamp) &&
    latitude >= -90 &&
    latitude <= 90 &&
    longitude >= -180 &&
    longitude <= 180 &&
    accuracy >= 0 &&
    timestamp > 0
  );
}

export function isLocationFresh(location, now = Date.now()) {
  if (!isValidLocation(location)) return false;

  const age = now - location.timestamp;

  return (
    age >= 0 &&
    age <= LOCATION_CONFIG.maxLocationAge
  );
}

export function hasLowAccuracy(location) {
  return (
    isValidLocation(location) &&
    location.accuracy >
      LOCATION_CONFIG.lowAccuracyThreshold
  );
}

export function getLocationErrorMessage(error) {
  switch (error.code) {
    case 1:
      return "Location permission denied. Enable location access in your browser.";

    case 2:
      return "Your current location is unavailable. Check your device location settings.";

    case 3:
      return "Location request timed out. Please try again.";

    default:
      return "Unable to determine your current location.";
  }
}


export function isUsableStartLocation(location) {
  if (!location) return false;

  if (location.source === "manual") {
    return (
      Number.isFinite(location.latitude) &&
      Number.isFinite(location.longitude) &&
      location.latitude >= -90 &&
      location.latitude <= 90 &&
      location.longitude >= -180 &&
      location.longitude <= 180
    );
  }

  return isLocationFresh(location);
}

export function classifyLocationAccuracy(accuracy) {
  if (!Number.isFinite(accuracy) || accuracy < 0) {
    return {
      level: "unknown",
      label: "Unknown",
      message: "Location accuracy is unavailable."
    };
  }

  if (accuracy <= 10) {
    return {
      level: "excellent",
      label: "Excellent",
      message: "Small reported location uncertainty."
    };
  }

  if (accuracy <= 30) {
    return {
      level: "good",
      label: "Good",
      message: "Suitable for initial route planning."
    };
  }

  if (accuracy <= 100) {
    return {
      level: "moderate",
      label: "Moderate",
      message: "Your starting road may require confirmation."
    };
  }

  if (accuracy <= 300) {
    return {
      level: "poor",
      label: "Poor",
      message: "Your actual starting position may differ considerably."
    };
  }

  return {
    level: "very-poor",
    label: "Very poor",
    message: "Refresh or manually correct your starting location."
  };
}
