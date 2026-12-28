import math

from types import MappingProxyType


SAFETY_MODEL_VERSION = "1.3.0"


SAFETY_WEIGHTS = MappingProxyType({

    "crime_history": 21.4,

    "street_lighting": 21.4,

    "pedestrian_infrastructure": 11.4,

    "public_activity": 21.4,

    "essential_services": 21.4,

    "community_reports": 3.0

})


if not math.isclose(
    sum(SAFETY_WEIGHTS.values()),
    100.0,
    abs_tol=1e-9
):

    raise ValueError(
        "Safety weights must total 100"
    )


if any(
    weight < 0
    for weight in SAFETY_WEIGHTS.values()
):

    raise ValueError(
        "Safety weights cannot be negative"
    )
