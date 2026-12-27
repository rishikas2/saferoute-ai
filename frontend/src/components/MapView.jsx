import { MapPin as PickerPin } from "lucide-react";
import { createActivityGeoJSON } from "../utils/activity";
import { createLocationAccuracyData } from "../utils/geo";
import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";

maplibregl.setWorkerUrl(workerUrl);

const MAP_STYLES = {
  liberty: "https://tiles.openfreemap.org/styles/liberty",
  bright: "https://tiles.openfreemap.org/styles/bright",
  positron: "https://tiles.openfreemap.org/styles/positron"
};

export default function MapView({
  position,
  accuracy,
  located,
  destination,
  routes,
  selectedRouteId,
  onRouteSelect,
  manualStart,
  pickingStart,
  onPickStart,
  pickingDestination = false,
  onPickDestination,
  onCancelPick,
  pickerSeed = null,
  pinLabel = "",
  onPinLabelChange,
  pinResolving = false,
  activity,
  activityCategories = []
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);

  const lastFittedRoutes = useRef(null);
  const activityPopupRef = useRef(null);
  const markerRef = useRef(null);
  const destinationMarkerRef = useRef(null);

  const [style, setStyle] = useState("liberty");
  const [is3D, setIs3D] = useState(false);
  const [error, setError] = useState("");

  const [mapBusy, setMapBusy] = useState(true);

  const pickingLocation =
    pickingStart || pickingDestination;

  useEffect(() => {
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: MAP_STYLES.liberty,
      center: [88.3639, 22.5726],
      zoom: 14,
      pitch: 0,
      bearing: 0,
      maxZoom: 20,
      attributionControl: true
    });

    mapRef.current = map;

    map.addControl(
      new maplibregl.NavigationControl({
        visualizePitch: true
      }),
      "top-right"
    );

    map.addControl(
      new maplibregl.FullscreenControl(),
      "top-right"
    );

    map.addControl(
      new maplibregl.ScaleControl({
        unit: "metric"
      }),
      "bottom-left"
    );

    map.on("load", () => {
      setMapBusy(false);
    });

    map.on("idle", () => {
      setMapBusy(false);
    });

    map.on("error", (event) => {

      setMapBusy(false);
      console.error("Map error:", event.error);
      setError("Some map resources could not load.");
    });

    map.on("style.load", () => {
      setError("");
    });

    const observer = new ResizeObserver(() => {
      map.resize();
    });

    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      markerRef.current?.remove();
      markerRef.current = null;
      destinationMarkerRef.current?.remove();
      destinationMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!mapRef.current) return;

    if (!located) {
      markerRef.current?.remove();
      markerRef.current = null;
      return;
    }

    const coordinates = [position[1], position[0]];

    const locationLabel = manualStart
      ? "Manually selected starting point"
      : `Estimated location - accuracy ${Math.ceil(accuracy)} m`;

    if (!markerRef.current) {
      const markerElement = document.createElement("div");
      markerElement.className = "user-location-marker";

      markerRef.current = new maplibregl.Marker({
        element: markerElement
      })
        .setLngLat(coordinates)
        .setPopup(
          new maplibregl.Popup({
            offset: 20
          }).setText(
            locationLabel
          )
        )
        .addTo(mapRef.current);
    } else {
      markerRef.current.setLngLat(coordinates);

      markerRef.current.getPopup()?.setText(
        locationLabel
      );
    }

    mapRef.current.flyTo({
      center: coordinates,
      zoom: 17,
      duration: 1500
    });
  }, [position, located, accuracy, manualStart]);

  useEffect(() => {
    const map = mapRef.current;

    if (!map) return;

    destinationMarkerRef.current?.remove();
    destinationMarkerRef.current = null;

    if (!destination) return;

    const coordinates = [
      destination.longitude,
      destination.latitude
    ];

    destinationMarkerRef.current = new maplibregl.Marker({
      color: "#dc2626"
    })
      .setLngLat(coordinates)
      .setPopup(
        new maplibregl.Popup({
          offset: 25
        }).setText(destination.name)
      )
      .addTo(map);

    if (located) {
      const bounds = new maplibregl.LngLatBounds();

      bounds.extend([position[1], position[0]]);
      bounds.extend(coordinates);

      map.fitBounds(bounds, {
        padding: 70,
        maxZoom: 17,
        duration: 1500
      });
    } else {
      map.flyTo({
        center: coordinates,
        zoom: 16,
        duration: 1500
      });
    }
  }, [destination, position, located]);

  useEffect(() => {
    const map = mapRef.current;

    if (!map) return;

    const sourceId = "walking-route";
    const outlineId = "walking-route-outline";
    const layerId = "walking-route-line";
    const selectedLayerId = "walking-route-selected";

    function renderRoutes() {
      if (!map.isStyleLoaded()) {
        if (!routes.length) {
          map.getSource(sourceId)?.setData({
            type: "FeatureCollection",
            features: []
          });
        }
        return;
      }

      const data = {
        type: "FeatureCollection",
        features: routes.map((route) => ({
          type: "Feature",
          properties: {
            routeId: route.id
          },
          geometry: route.geometry
        }))
      };

      const source = map.getSource(sourceId);

      if (source) {
        source.setData(data);
      } else {
        map.addSource(sourceId, {
          type: "geojson",
          data
        });
      }

      if (!map.getLayer(outlineId)) {
        map.addLayer({
          id: outlineId,
          type: "line",
          source: sourceId,
          layout: {
            "line-cap": "round",
            "line-join": "round"
          },
          paint: {
            "line-color": "#ffffff",
            "line-width": 10
          }
        });
      }

      if (!map.getLayer(layerId)) {
        map.addLayer({
          id: layerId,
          type: "line",
          source: sourceId,
          layout: {
            "line-cap": "round",
            "line-join": "round"
          },
          paint: {
            "line-color": "#94a3b8",
            "line-width": 6,
            "line-opacity": 0.9
          }
        });
      }

      if (!map.getLayer(selectedLayerId)) {
        map.addLayer({
          id: selectedLayerId,
          type: "line",
          source: sourceId,
          layout: {
            "line-cap": "round",
            "line-join": "round"
          },
          paint: {
            "line-color": "#2563eb",
            "line-width": 7
          }
        });
      }

      map.setFilter(selectedLayerId, [
        "==",
        ["get", "routeId"],
        selectedRouteId ?? -1
      ]);
    }

    function handleRouteClick(event) {

      if (pickingStart || pickingDestination) {
        return;
      }




      if (map.getLayer("route-activity-points")) {

        const establishments = map.queryRenderedFeatures(
          event.point,
          { layers: ["route-activity-points"] }
        );

        if (establishments.length) {

          const properties = establishments[0].properties;

          activityPopupRef.current?.remove();

          const details = document.createElement("div");

          details.style.whiteSpace = "pre-line";

          details.textContent = [
            properties.name,
            properties.label,
            `${properties.proximity} m from route`,
            properties.status === "mapped"
              ? "Mapped classification"
              : "Classification requires review",
            "Current availability unverified"
          ].join("\\n");

          activityPopupRef.current = new maplibregl.Popup({
            offset: 15
          })
            .setLngLat(event.lngLat)
            .setDOMContent(details)
            .addTo(map);

          return;

        }

      }

      const layers = [selectedLayerId, layerId].filter(
        (id) => map.getLayer(id)
      );

      if (!layers.length) return;

      const features = map.queryRenderedFeatures(
        event.point,
        { layers }
      );

      if (features.length) {
        onRouteSelect(Number(features[0].properties.routeId));
      }
    }

    map.on("style.load", renderRoutes);
    map.on("click", handleRouteClick);

    renderRoutes();

    return () => {
      map.off("style.load", renderRoutes);
      map.off("click", handleRouteClick);
    };
  }, [
    routes,
    selectedRouteId,
    onRouteSelect,
    pickingStart,
    onPickStart,
    pickingDestination,
    onPickDestination
  ]);


  useEffect(() => {

    const map = mapRef.current;

    if (!map) return;

    if (!routes.length) {

      lastFittedRoutes.current = null;
      return;

    }

    if (pickingLocation) return;

    const frame = requestAnimationFrame(() => {

      map.resize();

      const selected = routes.find(
        (route) => route.id === selectedRouteId
      );

      const cameraRoutes =
        lastFittedRoutes.current === routes && selected
          ? [selected]
          : routes;

      const bounds = new maplibregl.LngLatBounds();

      cameraRoutes.forEach((route) => {

        route.geometry.coordinates.forEach((coordinate) => {

          bounds.extend(coordinate);

        });

      });

      if (bounds.isEmpty()) return;

      const canvas = map.getCanvas();

      const padding = Math.min(
        80,
        Math.max(
          24,
          Math.floor(
            Math.min(
              canvas.clientWidth,
              canvas.clientHeight
            ) * 0.16
          )
        )
      );

      map.fitBounds(bounds, {

        padding,
        maxZoom: 17,

        duration: window.matchMedia(
          "(prefers-reduced-motion: reduce)"
        ).matches ? 0 : 1000

      });

      lastFittedRoutes.current = routes;

    });

    return () => cancelAnimationFrame(frame);

  }, [routes, selectedRouteId, pickingLocation]);


  useEffect(() => {

    const map = mapRef.current;

    if (!map || !pickingLocation) return;

    const frame = requestAnimationFrame(() => {

      map.resize();

      activityPopupRef.current?.remove();

      const target =
        pickerSeed

          ? [
              pickerSeed.longitude,
              pickerSeed.latitude
            ]

          : pickingDestination && destination

          ? [destination.longitude, destination.latitude]

          : located && position

            ? [position[1], position[0]]

            : null;

      map.easeTo({

        ...(target ? {
          center: target,
          zoom: Math.max(map.getZoom(), 16)
        } : {}),

        pitch: 0,
        bearing: 0,

        duration: window.matchMedia(
          "(prefers-reduced-motion: reduce)"
        ).matches ? 0 : 600

      });

    });

    return () => cancelAnimationFrame(frame);

  }, [
    pickingLocation,
    pickingDestination,
    pickerSeed,
    destination,
    located,
    position
  ]);


  function confirmPickedLocation() {

    const map = mapRef.current;

    if (!map || mapBusy || error || pinResolving) return;

    const canvas = map.getCanvas();

    map.stop();

    const coordinates = map.unproject([

      canvas.clientWidth / 2,
      canvas.clientHeight / 2

    ]);

    const longitude = (
      (coordinates.lng + 180) % 360 + 360
    ) % 360 - 180;

    if (pickingStart) {

      onPickStart?.(
        coordinates.lat,
        longitude
      );

    } else if (pickingDestination) {

      onPickDestination?.(
        coordinates.lat,
        longitude
      );

    }

  }


  useEffect(() => {

    const map = mapRef.current;

    if (!map || !routes.length) return;

    if (window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches) return;

    let frame;

    function animateHighlight() {

      const layer = "walking-route-selected";

      if (!map.getLayer(layer)) return;

      map.setPaintProperty(
        layer,
        "line-opacity-transition",
        { duration: 0 }
      );

      map.setPaintProperty(
        layer,
        "line-opacity",
        0.3
      );

      cancelAnimationFrame(frame);

      frame = requestAnimationFrame(() => {

        if (!map.getLayer(layer)) return;

        map.setPaintProperty(
          layer,
          "line-opacity-transition",
          { duration: 450 }
        );

        map.setPaintProperty(
          layer,
          "line-opacity",
          1
        );

      });

    }

    map.on("style.load", animateHighlight);

    animateHighlight();

    return () => {

      cancelAnimationFrame(frame);

      map.off("style.load", animateHighlight);

    };

  }, [routes, selectedRouteId]);


  useEffect(() => {
    const map = mapRef.current;

    if (!map) return;

    const canvas = map.getCanvas();

    canvas.style.cursor = (pickingStart || pickingDestination) ? "grab" : "";

    return () => {
      canvas.style.cursor = "";
    };
  }, [pickingStart, pickingDestination]);



  useEffect(() => {

    const map = mapRef.current;

    if (!map) return;

    const sourceId = "location-accuracy";
    const fillId = "location-accuracy-fill";
    const outlineId = "location-accuracy-outline";

    const data = createLocationAccuracyData(
      position,
      accuracy,
      located,
      manualStart
    );

    function renderAccuracyCircle(styleReady = false) {

      const existingSource = map.getSource(sourceId);

      if (existingSource) {
        existingSource.setData(data);
        return;
      }

      if (!styleReady && !map.isStyleLoaded()) {
        return;
      }

      map.addSource(sourceId, {
        type: "geojson",
        data
      });

      const beforeLayer = map.getLayer("walking-route-outline")
        ? "walking-route-outline"
        : undefined;

      map.addLayer({
        id: fillId,
        type: "fill",
        source: sourceId,
        paint: {
          "fill-color": "#2563eb",
          "fill-opacity": 0.15
        }
      }, beforeLayer);

      map.addLayer({
        id: outlineId,
        type: "line",
        source: sourceId,
        paint: {
          "line-color": "#2563eb",
          "line-width": 1.5,
          "line-opacity": 0.7
        }
      }, beforeLayer);
    }

    function handleStyleLoad() {
      renderAccuracyCircle(true);
    }

    function handleIdle() {
      if (!map.getSource(sourceId)) {
        renderAccuracyCircle();
      }
    }

    map.on("style.load", handleStyleLoad);
    map.on("idle", handleIdle);

    renderAccuracyCircle();

    return () => {
      map.off("style.load", handleStyleLoad);
      map.off("idle", handleIdle);
    };

  }, [position, accuracy, located, manualStart]);



  useEffect(() => {

    const map = mapRef.current;

    if (!map) return;

    const sourceId = "route-activity-source";
    const layerId = "route-activity-points";

    const data = createActivityGeoJSON(
      activity,
      activityCategories
    );

    function renderActivity(styleReady = false) {

      const existing = map.getSource(sourceId);

      if (existing) {

        existing.setData(data);

      } else {

        if (!styleReady && !map.isStyleLoaded()) return;

        map.addSource(sourceId, {
          type: "geojson",
          data
        });

      }

      if (!map.getLayer(layerId)) {

        map.addLayer({

          id: layerId,

          type: "circle",

          source: sourceId,

          paint: {

            "circle-radius": 7,

            "circle-color": [
              "match",
              ["get", "category"],
              "hospital", "#dc2626",
              "police", "#7c3aed",
              "pharmacy", "#0d9488",
              "shop", "#d97706",
              "food_establishment", "#0891b2",
              "#64748b"
            ],

            "circle-opacity": [
              "case",
              ["==", ["get", "status"], "mapped"],
              1,
              0.5
            ],

            "circle-stroke-color": "#ffffff",

            "circle-stroke-width": 2

          }

        });

      }

    }

    function handleStyleLoad() {
      activityPopupRef.current?.remove();
      renderActivity(true);
    }

    function handleIdle() {

      if (!map.getSource(sourceId) ||
          !map.getLayer(layerId)) {

        renderActivity();

      }

    }

    map.on("style.load", handleStyleLoad);
    map.on("idle", handleIdle);

    renderActivity();

    return () => {

      activityPopupRef.current?.remove();

      map.off("style.load", handleStyleLoad);
      map.off("idle", handleIdle);

    };

  }, [activity, activityCategories]);


  function changeStyle(nextStyle) {

    setMapBusy(true);
    setStyle(nextStyle);
    setError("");
    mapRef.current?.setStyle(MAP_STYLES[nextStyle], { diff: false });
  }

  function toggle3D() {
    const nextMode = !is3D;

    setIs3D(nextMode);

    mapRef.current?.easeTo({
      pitch: nextMode ? 60 : 0,
      bearing: nextMode ? -20 : 0,
      duration: 1000
    });
  }

  function recenter() {
    if (!located || !mapRef.current) return;

    mapRef.current.flyTo({
      center: [position[1], position[0]],
      zoom: 17,
      duration: 1200
    });
  }

  return (
    <div
      className={`modern-map-wrapper${
        pickingLocation ? " sr-map-picking" : ""
      }`}
    >

      <div
        ref={containerRef}
        className="modern-map"
      />

      {mapBusy && (
        <div className="sr-map-loading" role="status">

          <div className="sr-map-spinner" />

          Loading map...

        </div>
      )}

      {pickingLocation && (

        <>

          <button
            type="button"
            className="sr-map-back"
            onClick={onCancelPick}
          >
            Back
          </button>

          <div
            className="sr-center-pin"
            aria-hidden="true"
          >

            <PickerPin
              size={52}
              strokeWidth={2.5}
            />

          </div>

          <div className="sr-picker-controls">

            <h3>

              {pickingStart
                ? "Choose starting point"
                : "Choose destination"}

            </h3>

            <p>
              Move the map beneath the pin.
            </p>

            {pickerSeed?.name && (

              <p className="sr-picker-seed">
                Near {pickerSeed.name}
              </p>

            )}

            <label className="sr-pin-label">

              Location name (optional)

              <input
                value={pinLabel}
                maxLength={100}
                placeholder="e.g. College main gate"
                disabled={pinResolving}
                onChange={(event) =>
                  onPinLabelChange?.(event.target.value)
                }
              />

            </label>

            {error && (
              <button
                type="button"
                onClick={() => changeStyle(style)}
              >
                Retry map
              </button>
            )}

            <button
              type="button"
              className="sr-confirm-location"
              disabled={mapBusy || Boolean(error) || pinResolving}
              onClick={confirmPickedLocation}
            >
              {pinResolving
                ? "Confirming location..."
                : "Confirm location"}
            </button>

          </div>

        </>

      )}

      <div className="map-toolbar">

        <select
          value={style}
          onChange={(event) =>
            changeStyle(event.target.value)
          }
          aria-label="Map style"
        >
          <option value="liberty">Street Map</option>
          <option value="bright">Bright Map</option>
          <option value="positron">Minimal Map</option>
        </select>

        <button onClick={toggle3D}>
          {is3D ? "2D View" : "3D View"}
        </button>

        <button
          onClick={recenter}
          disabled={!located}
        >
          {manualStart ? "Starting point" : "My Location"}
        </button>

      </div>

      {error && (
        <div className="map-load-error">
          {error}
        </div>
      )}

    </div>
  );
}





