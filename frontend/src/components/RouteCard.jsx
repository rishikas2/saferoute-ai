import {
  Footprints,
  Clock,
  Route,
  Info,
  CheckCircle2,
  Circle
} from "lucide-react";

export default function RouteCard({
  route,
  selected,
  onSelect
}) {
  if (!route) return null;

  return (
    <button
      type="button"
      className={`walking-route-card ${
        selected ? "route-selected" : "route-unselected"
      }`}
      onClick={onSelect}
      aria-pressed={selected}
    >
      <div className="walking-route-heading">
        <Footprints size={20} />

        <h3>Route {route.id}</h3>

        <span className="route-selection-icon">
          {selected ? (
            <CheckCircle2 size={20} />
          ) : (
            <Circle size={20} />
          )}
        </span>
      </div>

      <div className="walking-route-metrics">
        <div className="walking-route-metric">
          <Clock size={18} />

          <div>
            <strong>{route.duration_minutes} min</strong>
            <span>Estimated time</span>
          </div>
        </div>

        <div className="walking-route-metric">
          <Route size={18} />

          <div>
            <strong>{route.distance_km} km</strong>
            <span>Walking distance</span>
          </div>
        </div>
      </div>

      <div className="walking-route-notice">
        <Info size={16} />
        <span>Safety assessment pending.</span>
      </div>
    </button>
  );
}
