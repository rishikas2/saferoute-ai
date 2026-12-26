const API_BASE_URL =
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000";

export async function checkHealth() {
  const response = await fetch(
    `${API_BASE_URL}/api/health`
  );

  if (!response.ok) {
    throw new Error("Backend connection failed");
  }

  return response.json();
}

export async function searchDestination(query, signal) {
  const params = new URLSearchParams({
    q: query.trim()
  });

  const response = await fetch(
    `${API_BASE_URL}/api/geocode/search?${params}`,
    { signal }
  );

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));

    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Destination search failed. Please try again."
    );
  }

  return response.json();
}

export async function getWalkingRoutes(start, destination, signal) {
    const params = new URLSearchParams({
        start_lat: String(start[0]),
        start_lon: String(start[1]),
        end_lat: String(destination.latitude),
        end_lon: String(destination.longitude)
    });

    const response = await fetch(
        `${API_BASE_URL}/api/routes/walking?${params}`,
        { signal }
    );

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));

        throw new Error(
            typeof error.detail === "string"
                ? error.detail
                : "Unable to calculate walking routes."
        );
    }

    return response.json();
}
