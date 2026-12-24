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

export default function MapView({ position, located, destination, routes, selectedRouteId, onRouteSelect }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const destinationMarkerRef = useRef(null);

  const [style, setStyle] = useState("liberty");
  const [is3D, setIs3D] = useState(false);
  const [error, setError] = useState("");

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

    map.on("error", (event) => {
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
    if (!mapRef.current || !located) return;

    const coordinates = [position[1], position[0]];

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
          }).setText("Your current location")
        )
        .addTo(mapRef.current);
    } else {
      markerRef.current.setLngLat(coordinates);
    }

    mapRef.current.flyTo({
      center: coordinates,
      zoom: 17,
      duration: 1500
    });
  }, [position, located]);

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
      if (!map.isStyleLoaded()) return;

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
  }, [routes, selectedRouteId, onRouteSelect]);

  useEffect(() => {
    const map = mapRef.current;

    if (!map || !routes.length) return;

    const bounds = new maplibregl.LngLatBounds();

    routes.forEach((route) => {
      route.geometry.coordinates.forEach((coordinate) => {
        bounds.extend(coordinate);
      });
    });

    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, {
        padding: 80,
        maxZoom: 17,
        duration: 1500
      });
    }
  }, [routes]);

  function changeStyle(nextStyle) {
    setStyle(nextStyle);
    setError("");
    mapRef.current?.setStyle(MAP_STYLES[nextStyle]);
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
    <div className="modern-map-wrapper">

      <div
        ref={containerRef}
        className="modern-map"
      />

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
          My Location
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





