import { useEffect, useState } from "react";
import {
  ShieldCheck,
  MapPin,
  LocateFixed,
  Navigation,
  Hospital,
  Shield,
  Pill,
  Info
} from "lucide-react";

import MapView from "../components/MapView";
import useGeolocation from "../hooks/useGeolocation";
import { checkHealth } from "../services/api";

export default function Home() {
  const [connected, setConnected] = useState(false);
  const [destination, setDestination] = useState("");
  const [message, setMessage] = useState("");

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

  function searchRoute(event) {
    event.preventDefault();
    setMessage("Route generation will be enabled in the next development step.");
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

          <form onSubmit={searchRoute}>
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
              onClick={locate}
              disabled={loading}
            >
              <LocateFixed size={18} />
              {loading ? "Detecting..." : "Use my location"}
            </button>

            {error && <p className="error">{error}</p>}

            <label>Destination</label>

            <input
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              placeholder="Enter destination"
              required
            />

            <button className="primary-button" type="submit">
              <Navigation size={18} />
              Find routes
            </button>
          </form>

          {message && <p className="muted">{message}</p>}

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
              Safety information is advisory and does not
              guarantee personal safety.
            </p>
          </div>
        </aside>

        <section className="map-panel">
          <MapView position={position} located={located} />
        </section>
      </main>
    </div>
  );
}
