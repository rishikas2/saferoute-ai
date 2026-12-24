import { Footprints, Clock, Route, Info } from "lucide-react";

export default function RouteCard({ route }) {
    if (!route) return null;

    return (
        <div className="walking-route-card">
            <div className="walking-route-heading">
                <Footprints size={20} />
                <h3>Walking Route</h3>
            </div>

            <div className="walking-route-metrics">
                <div className="walking-route-metric">
                    <Clock size={18} />
                    <div>
                        <strong>
                            {route.duration_minutes} min
                        </strong>
                        <span>Estimated time</span>
                    </div>
                </div>

                <div className="walking-route-metric">
                    <Route size={18} />
                    <div>
                        <strong>
                            {route.distance_km} km
                        </strong>
                        <span>Walking distance</span>
                    </div>
                </div>
            </div>

            <div className="walking-route-notice">
                <Info size={16} />
                <span>
                    Safety assessment is not yet available
                    for this route.
                </span>
            </div>

            <div className="walking-route-attribution">
                Routing by OpenRouteService and
                OpenStreetMap contributors.
            </div>
        </div>
    );
}
