const FACTOR_LABELS = {
  crime_history: "Crime history",
  street_lighting: "Street lighting",
  pedestrian_infrastructure: "Pedestrian infrastructure",
  public_activity: "Public activity",
  essential_services: "Essential services",
  community_reports: "Community reports"
};

function formatNumber(value) {
  if (value == null) return "Unavailable";

  const number = Number(value);

  return Number.isFinite(number)
    ? number.toFixed(1)
    : "Unavailable";
}

export default function SafetyScore({
  assessment,
  compact = false
}) {

  if (!assessment) {
    return (
      <span className="sr-safety-message">
        Safety assessment unavailable.
      </span>
    );
  }

  const coverage = Math.max(
    0,
    Math.min(
      100,
      Number(assessment.evidence_coverage_pct) || 0
    )
  );

  const hasAdjustedIndex =
    coverage > 0 &&
    assessment.evidence_adjusted_index != null &&
    Number.isFinite(
      Number(assessment.evidence_adjusted_index)
    );

  const factors = assessment.factors || {};


  const summary = (

    <span className="sr-safety-summary">

      <span className="sr-safety-metrics">

        <span>

          <small>Evidence-adjusted index</small>

          <strong>

            {hasAdjustedIndex
              ? `${formatNumber(assessment.evidence_adjusted_index)}/100`
              : "Unavailable"}

          </strong>

        </span>

        <span>

          <small>Evidence coverage</small>

          <strong>{formatNumber(coverage)}%</strong>

        </span>

      </span>

      <span
        className="sr-safety-progress"
        role="meter"
        aria-label="Evidence coverage"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={coverage}
      >

        <span style={{ width: `${coverage}%` }} />

      </span>

      <small className="sr-safety-message">

        {!hasAdjustedIndex

          ? "No usable assessment evidence."

          : coverage < 60

            ? "Incomplete evidence. Overall safety remains uncertain."

            : "Experimental assessment, not a safety guarantee."}

      </small>

    </span>

  );


  if (compact) return summary;

  return (

    <section className="sr-safety-details">

      {summary}

      <p className="sr-safety-message">
        This experimental assessment is not a
        guarantee or probability of personal safety.
      </p>

      <div className="sr-safety-factors">

        {Object.entries(FACTOR_LABELS).map(
          ([key, label]) => {

            const factor = factors[key];

            const assessed =
              factor &&
              Number(factor.coverage_pct) > 0;

            return (

              <div className="sr-safety-factor" key={key}>

                <div className="sr-safety-factor-heading">
                  <strong>{label}</strong>
                  <span>
                    {factor
                      ? `${factor.weight_pct}% weight`
                      : ""}
                  </span>
                </div>

                <small>
                  {assessed
                    ? `${formatNumber(factor.coverage_pct)}% assessed`
                    : "Not assessed"}
                </small>

                {factor?.reason && (
                  <p>{factor.reason}</p>
                )}

              </div>
            );
          }
        )}

      </div>

      {assessment.time_context?.departure && (

        <div className="sr-safety-factor">

          <strong>Journey conditions</strong>

          <p>
            Departure:{" "}
            {assessment.time_context.departure.daylight_phase}
          </p>

          {assessment.time_context.route_phase && (
            <p>
              Journey:{" "}
              {assessment.time_context.route_phase}
            </p>
          )}

        </div>
      )}

      {assessment.warnings?.length > 0 && (

        <div className="sr-safety-warnings">

          <strong>Assessment limitations</strong>

          <ul>
            {assessment.warnings.map((warning, index) => (
              <li key={index}>{warning}</li>
            ))}
          </ul>

        </div>
      )}

    </section>
  );
}


export function SafetyComparison({
  comparison,
  routes = []
}) {

  if (!comparison || routes.length < 2) {
    return null;
  }

  const preferred =
    comparison.status === "distinct_evidence_preference"
      ? routes[comparison.preferred_route_index]
      : null;

  return (

    <div className="sr-safety-comparison" role="status">

      <strong>
        {preferred
          ? `Route ${preferred.id}: stronger assessed evidence`
          : "No clear safety preference"}
      </strong>

      <p>
        {comparison.reason ||
          "Compare available route information."}
      </p>

    </div>
  );
}
