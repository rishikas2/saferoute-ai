export const ACTIVITY_CATEGORIES = [
  { id: "hospital", label: "Hospitals", color: "#dc2626" },
  { id: "police", label: "Police stations", color: "#7c3aed" },
  { id: "pharmacy", label: "Pharmacies", color: "#0d9488" },
  { id: "shop", label: "Shops", color: "#d97706" },
  { id: "food_establishment", label: "Food establishments", color: "#0891b2" }
];

export const DEFAULT_ACTIVITY_CATEGORIES = [
  "hospital",
  "police",
  "pharmacy"
];

export function createActivityGeoJSON(activity, categories) {

  const features = Array.isArray(activity?.features)
    ? activity.features
    : [];

  return {
    type: "FeatureCollection",

    features: features
      .filter((feature) =>
        categories.includes(feature.category) &&
        Number.isFinite(feature.latitude) &&
        Number.isFinite(feature.longitude) &&
        Math.abs(feature.latitude) <= 90 &&
        Math.abs(feature.longitude) <= 180
      )

      .map((feature) => ({
        type: "Feature",

        properties: {
          osmId: feature.osm_id,

          name: feature.name || "Unnamed establishment",

          category: feature.category,

          label: ACTIVITY_CATEGORIES.find(
            (item) => item.id === feature.category
          )?.label || feature.category,

          proximity: feature.proximity_m ?? "Unknown",

          status: feature.classification_status || "unknown"
        },

        geometry: {
          type: "Point",

          coordinates: [
            feature.longitude,
            feature.latitude
          ]
        }
      }))
  };
}
