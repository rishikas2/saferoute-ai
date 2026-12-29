import React from "react";
import "./ExperimentalCrimeScore.css";

function formatScore(value) {
    if (value == null) return "Unassessed";

    const number = Number(value);

    return Number.isFinite(number)
        ? number.toFixed(1)
        : "Unassessed";
}

export default function ExperimentalCrimeScore({
    assessment,
    compact = false
}) {
    const crime =
        assessment?.experimental_crime_assessment;

    const combined =
        assessment?.experimental_safety_assessment;

    if (!crime) return null;

    const available =
        crime.status === "experimental_evaluated" &&
        crime.experimental_crime_score != null;

    const combinedAvailable =
        combined?.status === "experimental_evaluated" &&
        combined?.evidence_adjusted_index != null;

    return (
        <div className="sr-experimental-crime">

            <div className="sr-crime-heading">
                Historical crime assessment
            </div>

            <div className="sr-crime-status">
                Experimental · Unverified historical boundaries
            </div>

            {available ? (
                <>
                    <div className="sr-crime-metrics">
                        <div>
                            <span>Crime index</span>
                            <strong>
                                {formatScore(
                                    crime.experimental_crime_score
                                )}/100
                            </strong>
                        </div>

                        <div>
                            <span>Component coverage</span>
                            <strong>
                                {formatScore(
                                    crime.experimental_coverage_pct
                                )}%
                            </strong>
                        </div>
                    </div>

                    {combinedAvailable && (
                        <div className="sr-crime-combined">

                            <span>
                                Experimental combined index
                            </span>

                            <strong>
                                {formatScore(
                                    combined.evidence_adjusted_index
                                )}/100
                            </strong>

                            <small>
                                Evidence coverage:{" "}
                                {formatScore(
                                    combined.evidence_coverage_pct
                                )}%
                            </small>

                        </div>
                    )}

                    {!compact && (
                        <>
                            <div className="sr-crime-areas">

                                <strong>
                                    Historical reporting areas
                                </strong>

                                {(crime.reporting_areas || []).map(
                                    (area, index) => (
                                        <div
                                            key={`${area.area_name}-${index}`}
                                            className="sr-crime-area"
                                        >
                                            <span>
                                                {area.area_name}

                                                <small>
                                                    {area.spatial_resolution
                                                        ?.replaceAll("_", " ")}
                                                </small>
                                            </span>

                                            <span>
                                                {formatScore(
                                                    area.route_coverage_pct
                                                )}%
                                            </span>
                                        </div>
                                    )
                                )}

                            </div>

                            <div className="sr-crime-note">
                                Historical reference year:{" "}
                                {crime.reference_year || 2023}.
                                This relative crime indicator is not
                                a probability of personal safety.
                                Broader reporting areas cannot
                                distinguish individual streets.
                            </div>
                        </>
                    )}
                </>
            ) : (
                <div className="sr-crime-note">
                    Compatible historical crime evidence
                    is unavailable for this route.
                </div>
            )}

        </div>
    );
}
