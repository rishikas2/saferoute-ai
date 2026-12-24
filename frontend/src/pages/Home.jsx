import { useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  MapPin,
  LocateFixed,
  Hospital,
  Shield,
  Pill,
  Info,
  Footprints,
  LoaderCircle
} from "lucide-react";

import MapView from "../components/MapView";
import SearchPanel from "../components/SearchPanel";
import RouteCard from "../components/RouteCard";
import useGeolocation from "../hooks/useGeolocation";
import { checkHealth, getWalkingRoutes } from "../services/api";

export default function Home() {
  const [connected, setConnected] = useState(false);
  const [selectedDestination, setSelectedDestination] = useState(null);

  const [routes, setRoutes] = useState([]);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [routeError, setRouteError] = useState("");

  const requestRef = useRef(null);

  const {
    position,
    located,
    loading,
    error,
    locate
  } = useGeolocation();

  useEffect(() => {
    checkHealth()
      .then((data) => setConnected(data.status === "healthy"))
      .catch(() => setConnected(false));
  }, []);

  useEffect(() => {
    return () => requestRef.current?.abort();
  }, []);

  function clearRoutes() {
    requestRef.current?.abort();
    requestRef.current = null;

    setRoutes([]);
    setSelectedRouteId(null);
    setRouteError("");
    setRouteLoading(false);
  }

  function handleDestination(destination) {
    clearRoutes();
    setSelectedDestination(destination);
  }

  function handleLocate() {
    clearRoutes();
    locate();
  }

  async function findRoutes() {
    if (!located || !selectedDestination || loading) return;

    clearRoutes();

    const controller = new AbortController();
    requestRef.current = controller;

    setRouteLoading(true);

    try {
      const data = await getWalkingRoutes(
        position,
        selectedDestination,
        controller.signal
      );

      if (controller.signal.aborted) return;

      if (!data.routes?.length) {
        throw new Error("No walking routes were found.");
      }

      setRoutes(data.routes);
      setSelectedRouteId(data.routes[0].id);

    } catch (err) {
      if (!controller.signal.aborted) {
        setRouteError(
          err.message || "Unable to calculate walking routes."
        );
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setRouteLoading(false);
      }
    }
  }

  

  return (
    <div className="dashboard">
      <header className="navbar">
        <div className="brand">
          <ShieldCheck size={32} />
          <div>
            <h1>SafeRoute AI</h1>
            <small>Safety-aware navigation</small>
          </div>
        </div>

        <div className={connected ? "connection online" : "connection offline"}>
          <span className="status-dot" />
          {connected ? "System online" : "Backend unavailable"}
        </div>
      </header>

      <main className="workspace">
        <aside className="sidebar">
          <h2>Plan your journey</h2>

          <p className="muted">
            Explore pedestrian routes and safety information.
          </p>

          <label>Starting location</label>

          <div className="location-field">
            <MapPin size={18} />
            <span>
              {located ? "Current location detected" : "Location not detected"}
            </span>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={handleLocate}
            disabled={loading}
          >
            <LocateFixed size={18} />
            {loading ? "Detecting..." : "Use my location"}
          </button>

          {error && <p className="error">{error}</p>}

          <SearchPanel onSelect={handleDestination} />

          <button
            type="button"
            className="find-route-button"
            onClick={findRoutes}
            disabled={
              !located ||
              !selectedDestination ||
              routeLoading ||
              loading
            }
          >
            {routeLoading ? (
              <LoaderCircle size={18} className="spinner" />
            ) : (
              <Footprints size={18} />
            )}

            {routeLoading
              ? "Calculating walking routes..."
              : "Find Walking Routes"}
          </button>

          {!located && (
            <p className="route-helper">
              Enable your current location to calculate a route.
            </p>
          )}

          {located && !selectedDestination && (
            <p className="route-helper">
              Search and select your destination.
            </p>
          )}

          {routeError && (
            <div className="route-error" role="alert">
              {routeError}
            </div>
          )}

          {routes.length > 0 && (
            <div className="route-options">
              <h3>
                {routes.length} Walking {routes.length === 1 ? "Route" : "Routes"}
              </h3>

              <p className="route-helper">
                Select a route to highlight it on the map.
              </p>

              {routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  selected={selectedRouteId === route.id}
                  onSelect={() => setSelectedRouteId(route.id)}
                />
              ))}

              <p className="walking-route-attribution">
                Routing by OpenRouteService and OpenStreetMap contributors.
              </p>
            </div>
          )}

          <hr />

          <h3>Nearby essential services</h3>

          <div className="service">
            <Shield size={20} />
            Police stations
            <small>Coming soon</small>
          </div>

          <div className="service">
            <Hospital size={20} />
            Hospitals
            <small>Coming soon</small>
          </div>

          <div className="service">
            <Pill size={20} />
            Pharmacies
            <small>Coming soon</small>
          </div>

          <div className="disclaimer">
            <Info size={20} />
            <p>
              Safety information is advisory and does
              not guarantee personal safety.
            </p>
          </div>
        </aside>

        <section className="map-panel">
          <MapView
            position={position}
            located={located}
            destination={selectedDestination}
            routes={routes}
            selectedRouteId={selectedRouteId}
            onRouteSelect={setSelectedRouteId}
          />
        </section>
      </main>
    </div>
  );
}

