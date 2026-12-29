import {
  ShieldAlert,
  Lightbulb,
  Footprints,
  Users,
  HeartPulse,
  MessageSquare,
  Moon,
  Sun,
  Info
} from "lucide-react";

import "./SafetyOverview.css";

const FACTORS = [
  ["crime_history", "Crime history", ShieldAlert],
  ["street_lighting", "Street lighting", Lightbulb],
  ["pedestrian_infrastructure", "Walking conditions", Footprints],
  ["public_activity", "Public activity", Users],
  ["essential_services", "Essential services", HeartPulse],
  ["community_reports", "Community reports", MessageSquare]
];

function formatNumber(value) {
  if (value == null) return "Unavailable";

  const number = Number(value);

  return Number.isFinite(number)
    ? number.toFixed(1)
    : "Unavailable";
}

function validScore(value) {
  return (
    value != null &&
    Number.isFinite(Number(value)) &&
    Number(value) >= 0 &&
    Number(value) <= 100
  );
}

function clamp(value) {
  return Math.max(
    0,
    Math.min(100, Number(value) || 0)
  );
}

function describeFactor(key, factor, crime) {

  const coverage = clamp(factor?.coverage_pct);

  if (key === "crime_history") {

    if (
      crime?.status === "experimental_evaluated" &&
      validScore(crime.experimental_crime_score) &&
      Number(crime.experimental_coverage_pct) > 0
    ) {
      return {
        text: "Historical data available (experimental)",
        unknown: false
      };
    }

    return {
      text: coverage > 0
        ? "Historical information available"
        : "Crime information unavailable",
      unknown: coverage === 0
    };
  }

  if (coverage === 0) {

    const messages = {
      street_lighting: "Lighting information unavailable",
      pedestrian_infrastructure: "Walking conditions unknown",
      public_activity: "Public activity information unavailable",
      essential_services: "Nearby services could not be assessed",
      community_reports: "No verified reports available"
    };

    return {
      text: messages[key],
      unknown: true
    };
  }

  const messages = {
    street_lighting: "Mapped lighting information available",
    pedestrian_infrastructure: "Mapped walking conditions available",
    public_activity: "Some shops and eateries mapped",
    essential_services: "Some nearby services mapped",
    community_reports: "Verified reports available"
  };

  return {
    text: messages[key],
    unknown: false
  };
}

export default function SafetyScore({
  assessment,
  compact = false
}) {

  if (!assessment) {
    return (
      <span className="sr-safety-message">
        Safety information unavailable.
      </span>
    );
  }

  const crime =
    assessment.experimental_crime_assessment;

  const combined =
    assessment.experimental_safety_assessment;

  const hasCrime =
    crime?.status === "experimental_evaluated" &&
    validScore(crime.experimental_crime_score) &&
    Number(crime.experimental_coverage_pct) > 0;

  const useExperimental =
    hasCrime &&
    combined?.status === "experimental_evaluated" &&
    validScore(combined.evidence_adjusted_index) &&
    Number(combined.evidence_coverage_pct) > 0;

  const displayed = useExperimental
    ? combined
    : assessment;

  const coverage = clamp(
    displayed.evidence_coverage_pct
  );

  const hasScore =
    coverage > 0 &&
    validScore(displayed.evidence_adjusted_index);

  const factors = assessment.factors || {};

  const time = assessment.time_context || {};

  const phases = [
    time.departure?.daylight_phase,
    time.route_phase,
    ...(time.phases_encountered || [])
  ];

  const includesNight = phases.includes("night");

  const reducedDaylight =
    includesNight || phases.includes("twilight");

  const lightingUnknown =
    clamp(factors.street_lighting?.coverage_pct) === 0;

  const summary = (
    <span className="sr-safety-summary">

      <span className="sr-safety-metrics">

        <span>
          <small>Safety index (experimental)</small>

          <strong>
            {hasScore
              ? `${formatNumber(
                  displayed.evidence_adjusted_index
                )}/100`
              : "Unavailable"}
          </strong>
        </span>

        <span>
          <small>Data coverage</small>
          <strong>{formatNumber(coverage)}%</strong>
        </span>

      </span>

      <span
        className="sr-safety-progress"
        role="meter"
        aria-label="Data coverage"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={coverage}
      >
        <span style={{ width: `${coverage}%` }} />
      </span>

      <small className="sr-safety-message">
        {!hasScore
          ? "Not enough information to assess this route."
          : coverage < 60
            ? "Limited data. Overall safety is uncertain."
            : "Based on available data, not a safety guarantee."}
      </small>

      {useExperimental && (
        <small className="sr-safety-message">
          Includes experimental crime data.
        </small>
      )}

    </span>
  );

  if (compact) return summary;

  return (

    <section className="sr-safety-details sr-simple-safety">

      {summary}

      <div className="sr-overview-heading">
        What to expect on your route
      </div>

      <div className="sr-overview-list">

        {FACTORS.map(([key, label, Icon]) => {

          const item = describeFactor(
            key,
            factors[key],
            crime
          );

          const experimentalCrime =
            key === "crime_history" && hasCrime;

          const factor = factors[key];

          const factorScore = experimentalCrime
            ? crime.experimental_crime_score
            : factor?.score;

          const factorCoverage = clamp(
            experimentalCrime
              ? crime.experimental_coverage_pct
              : factor?.coverage_pct
          );

          const available =
            factorCoverage > 0 &&
            validScore(factorScore);

          return (
            <div className="sr-overview-row" key={key}>

              <div className="sr-overview-icon">
                <Icon size={19} strokeWidth={1.7} />
              </div>

              <div className="sr-overview-copy">

                <strong>{label}</strong>

                <small className={
                  item.unknown
                    ? "sr-overview-unknown"
                    : ""
                }>
                  {item.text}
                </small>

              </div>

              <div className="sr-overview-factor-metric">

                <strong className={
                  available
                    ? "sr-factor-value"
                    : "sr-factor-value sr-factor-unknown"
                }>

                  {available
                    ? formatNumber(factorScore)
                    : "?"}

                  {available && <small>/100</small>}

                </strong>

                <small className="sr-factor-coverage">

                  {factorCoverage > 0
                    ? `${formatNumber(factorCoverage)}% coverage`
                    : "No data"}

                </small>

              </div>

            </div>
          );
        })}

      </div>

      {time.departure && (

        <div className="sr-journey-notice">

          {reducedDaylight
            ? <Moon size={22} />
            : <Sun size={22} />}

          <div>

            <strong>
              {includesNight
                ? "Night journey"
                : reducedDaylight
                  ? "Reduced daylight"
                  : "Daytime journey"}
            </strong>

            <p>
              {reducedDaylight
                ? lightingUnknown
                  ? "Lighting could not be assessed. Prefer familiar, well-lit streets where possible."
                  : "Pay attention to lighting and your surroundings."
                : "Stay aware of traffic and your surroundings."}
            </p>

          </div>

        </div>
      )}

      <p className="sr-overview-disclaimer">
        Mapped information may be incomplete or outdated.
        This assessment is not a guarantee of safety.
      </p>

      <details className="sr-technical-details">

        <summary>
          <Info size={16} />
          How is this score calculated?
        </summary>

        <div className="sr-technical-content">

          <p>
            We combine historical crime information,
            lighting, walking conditions, public activity,
            nearby services and community reports.
          </p>

          <p>
            Missing information is treated as unknown.
            It is not evidence that a road is safe or unsafe.
          </p>

          {FACTORS.map(([key, label]) => {

            const factor = factors[key];

            const experimentalCrime =
              key === "crime_history" && hasCrime;

            const factorCoverage = experimentalCrime
              ? crime.experimental_coverage_pct
              : factor?.coverage_pct;

            const factorScore = experimentalCrime
              ? crime.experimental_crime_score
              : factor?.score;

            return (

              <div
                className="sr-safety-factor"
                key={key}
              >

                <div className="sr-safety-factor-heading">

                  <strong>{label}</strong>

                  <span>
                    {factor?.weight_pct != null
                      ? `${factor.weight_pct}% weight`
                      : ""}
                  </span>

                </div>

                <p>
                  Score: {formatNumber(factorScore)}
                </p>

                <small>
                  Coverage: {formatNumber(factorCoverage)}%
                </small>

                {experimentalCrime ? (

                  <>
                    <p>
                      Experimental historical indicator.
                      Historical boundaries are unverified.
                    </p>

                    <p>
                      Reference year:{" "}
                      {crime.reference_year ?? "Unavailable"}
                    </p>

                    {(crime.reporting_areas || []).map(
                      (area, index) => (

                        <p key={`${area.area_name}-${index}`}>

                          {area.area_name}
                          {" - "}
                          {formatNumber(
                            area.route_coverage_pct
                          )}% of route

                        </p>

                      )
                    )}

                  </>

                ) : (

                  factor?.reason && (
                    <p>{factor.reason}</p>
                  )

                )}

              </div>
            );
          })}

          <div className="sr-safety-factor">

            <strong>Evidence breakdown</strong>

            <p>
              Original index:{" "}
              {formatNumber(
                assessment.evidence_adjusted_index
              )}
            </p>

            <p>
              Original coverage:{" "}
              {formatNumber(
                assessment.evidence_coverage_pct
              )}%
            </p>

            {useExperimental && (

              <>
                <p>
                  Experimental crime coverage added:{" "}
                  {formatNumber(
                    combined.crime_coverage_added_pct_points
                  )} percentage points.
                </p>

                <p>
                  Route comparisons exclude experimental
                  crime indicators.
                </p>
              </>

            )}

          </div>

          {(assessment.warnings || []).length > 0 && (

            <div className="sr-safety-warnings">

              <strong>Assessment limitations</strong>

              <ul>
                {assessment.warnings.map(
                  (warning, index) => (

                    <li key={index}>{warning}</li>

                  )
                )}
              </ul>

            </div>
          )}

        </div>

      </details>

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
        {preferred
          ? "Based on available assessed evidence."
          : "Available evidence does not identify a clearly safer route."}
      </p>

      <small>
        Experimental crime data is excluded from this comparison.
      </small>

    </div>

  );
}
