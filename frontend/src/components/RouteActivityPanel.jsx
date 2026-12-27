import {
  ACTIVITY_CATEGORIES
} from "../utils/activity";


export default function RouteActivityPanel({
  activity,
  categories,
  onToggleCategory
}) {

  const metrics = activity?.activity_metrics;

  return (
    <section className="route-activity-panel">

      <h3>Activity along your route</h3>

      {!activity ? (

        <p className="muted">
          Find and select a walking route to explore
          essential services along your journey.
        </p>

      ) : (

        <>

          {activity.assessment_status === "unavailable" && (
            <p className="route-helper" role="status">
              Activity information is temporarily unavailable.
            </p>
          )}

          {activity.assessment_status === "insufficient_coverage" && (
            <p className="route-helper" role="status">
              This route extends beyond our imported geographical
              regions. Activity assessment is incomplete.
            </p>
          )}

          {metrics && (

            <div className="activity-metrics">

              <div>
                <small>Mapped activity coverage</small>

                <strong>
                  {metrics.mapped_activity_coverage_percent}%
                </strong>

                <progress
                  max={100}
                  value={metrics.mapped_activity_coverage_percent}
                  aria-label="Mapped activity coverage"
                />
              </div>

              <div>
                <small>Longest mapped activity gap</small>

                <strong>
                  {Math.round(
                    metrics.longest_mapped_activity_gap_m
                  )} m
                </strong>
              </div>

              <div>
                <small>Mapped establishments per km</small>

                <strong>
                  {metrics.mapped_establishments_per_km}
                </strong>
              </div>

            </div>
          )}

          {activity.counts && (

            <fieldset className="activity-filters">

              <legend>Show establishments on map</legend>

              {ACTIVITY_CATEGORIES.map((category) => (

                <label
                  className="activity-filter"
                  key={category.id}
                >

                  <input
                    type="checkbox"
                    checked={categories.includes(category.id)}
                    onChange={() =>
                      onToggleCategory(category.id)
                    }
                  />

                  <span
                    className="activity-color"
                    style={{
                      backgroundColor: category.color
                    }}
                  />

                  <span>{category.label}</span>

                  <strong>
                    {activity.counts[category.id] ?? 0}
                  </strong>

                </label>

              ))}

            </fieldset>

          )}

          {activity.needs_review > 0 && (
            <p className="route-helper">
              {activity.needs_review} mapped records require
              classification review.
            </p>
          )}

          <p className="route-helper">
            Mapped establishments do not confirm that people
            are currently present. Missing records do not
            necessarily indicate an isolated area.
          </p>

          <small className="muted">
            OpenStreetMap contributors
          </small>

        </>
      )}

    </section>
  );
}
