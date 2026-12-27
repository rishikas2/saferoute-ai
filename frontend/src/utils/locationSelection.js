import { createMapDestination } from "./mapDestination";


const API_BASE =
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000";


export function distanceBetween(a, b) {

  const radians = value => value * Math.PI / 180;

  const dLat = radians(b.latitude - a.latitude);

  const dLon = radians(b.longitude - a.longitude);

  const h =
    Math.sin(dLat / 2) ** 2 +

    Math.cos(radians(a.latitude)) *

    Math.cos(radians(b.latitude)) *

    Math.sin(dLon / 2) ** 2;

  return 6371000 * 2 *
    Math.asin(Math.sqrt(Math.min(1, h)));

}


export async function resolveConfirmedPin({
  latitude,
  longitude,
  kind,
  seed,
  customName = ""
}) {

  const base = createMapDestination(
    latitude,
    longitude
  );

  let name = customName.trim().slice(0, 100);

  const seedName =
    seed?.name ||
    seed?.display_name?.split(",")[0];

  const distance =
    seed &&
    Number.isFinite(seed.latitude) &&
    Number.isFinite(seed.longitude)

      ? distanceBetween(seed, base)

      : Infinity;

  if (!name && seedName && distance <= 15) {

    name = seedName;

  }

  if (!name) {

    const controller = new AbortController();

    const timeout = setTimeout(
      () => controller.abort(),
      2500
    );

    try {

      const params = new URLSearchParams({

        lat: String(latitude),

        lon: String(longitude)

      });

      const response = await fetch(

        `${API_BASE}/api/geocode/local-label?${params}`,

        { signal: controller.signal }

      );

      if (response.ok) {

        const data = await response.json();

        if (
          typeof data.name === "string" &&
          data.name.trim()
        ) {

          name = `Near ${data.name.trim()}`;

        }

      }

    } catch {

      // Naming failure must not prevent routing.

    } finally {

      clearTimeout(timeout);

    }

  }

  if (!name && seedName && distance <= 300) {

    name = seedName.startsWith("Near ")
      ? seedName
      : `Near ${seedName}`;

  }

  if (!name) {

    name = kind === "start"
      ? "Pinned starting point"
      : "Pinned destination";

  }

  return {
    ...base,
    name,
    display_name: name
  };

}
