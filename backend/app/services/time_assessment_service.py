import math
import calendar

from datetime import datetime, timedelta, timezone

from app.services.route_support_service import (
    validate_route
)


IST = timezone(timedelta(hours=5, minutes=30))

SEGMENT_LENGTH_M = 100
MAX_ROUTE_LENGTH_M = 20000

EARTH_RADIUS_M = 6371008.8


def normalize_time(value=None):

    if value is None:
        value = datetime.now(IST)

    if isinstance(value, str):
        value = datetime.fromisoformat(value)

    if not isinstance(value, datetime):
        raise ValueError("Invalid departure time")

    if value.utcoffset() is None:
        raise ValueError(
            "Departure time must include timezone"
        )

    return value.astimezone(IST)


def solar_elevation(latitude, longitude, when):

    when = normalize_time(when)

    latitude = float(latitude)
    longitude = float(longitude)

    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude")

    day = when.timetuple().tm_yday

    hour = (
        when.hour
        + when.minute / 60
        + when.second / 3600
    )

    days = 366 if calendar.isleap(when.year) else 365

    gamma = (
        2 * math.pi / days
        * (day - 1 + (hour - 12) / 24)
    )

    equation_of_time = 229.18 * (

        0.000075

        + 0.001868 * math.cos(gamma)

        - 0.032077 * math.sin(gamma)

        - 0.014615 * math.cos(2 * gamma)

        - 0.040849 * math.sin(2 * gamma)

    )

    declination = (

        0.006918

        - 0.399912 * math.cos(gamma)

        + 0.070257 * math.sin(gamma)

        - 0.006758 * math.cos(2 * gamma)

        + 0.000907 * math.sin(2 * gamma)

        - 0.002697 * math.cos(3 * gamma)

        + 0.001480 * math.sin(3 * gamma)

    )

    solar_time = (

        hour * 60

        + equation_of_time

        + 4 * longitude

        - 330

    ) % 1440

    hour_angle = math.radians(
        solar_time / 4 - 180
    )

    latitude_rad = math.radians(latitude)

    sine_elevation = (

        math.sin(latitude_rad)
        * math.sin(declination)

        + math.cos(latitude_rad)
        * math.cos(declination)
        * math.cos(hour_angle)

    )

    sine_elevation = max(
        -1.0, min(1.0, sine_elevation)
    )

    return math.degrees(
        math.asin(sine_elevation)
    )


def classify_daylight(elevation):

    if elevation >= -0.833:
        return "daylight"

    if elevation > -6:
        return "twilight"

    return "night"


def assess_daylight(latitude, longitude, when=None):

    when = normalize_time(when)

    elevation = solar_elevation(
        latitude, longitude, when
    )

    return {

        "local_time": when.isoformat(),

        "solar_elevation_deg": round(elevation, 2),

        "daylight_phase": classify_daylight(elevation),

        "artificial_lighting_relevant":
            elevation < -0.833,

        "actual_visibility_verified": False

    }


def distance_m(a, b):

    lon1, lat1 = map(math.radians, a)

    lon2, lat2 = map(math.radians, b)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = (

        math.sin(dlat / 2) ** 2

        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2

    )

    return (

        2 * EARTH_RADIUS_M
        * math.asin(
            math.sqrt(max(0, min(1, h)))
        )

    )


def assess_route_daylight(
    geometry,
    duration_s=None,
    departure_time=None
):

    geometry = validate_route(geometry)

    departure = normalize_time(departure_time)

    points = geometry["coordinates"]

    departure_context = assess_daylight(
        points[0][1],
        points[0][0],
        departure
    )

    if duration_s is None:

        return {

            "status": "departure_only",

            "departure": departure_context,

            "segments": [],

            "route_phase": None,

            "reason": "Journey duration unavailable"

        }

    duration_s = float(duration_s)

    if not math.isfinite(duration_s):
        raise ValueError("Invalid journey duration")

    if not 0 < duration_s <= 86400:
        raise ValueError("Unsupported journey duration")

    legs = []

    total_length = 0.0

    for a, b in zip(points, points[1:]):

        length = distance_m(a, b)

        if length <= 0:
            continue

        legs.append((a, b, length))

        total_length += length

    if not 0 < total_length <= MAX_ROUTE_LENGTH_M:

        return {

            "status": "unsupported_route_length",

            "departure": departure_context,

            "segments": [],

            "route_phase": None

        }

    phase_lengths = {

        "daylight": 0.0,

        "twilight": 0.0,

        "night": 0.0

    }

    segments = []

    leg_index = 0
    leg_start = 0.0

    segment_count = math.ceil(
        total_length / SEGMENT_LENGTH_M
    )

    for segment_id in range(segment_count):

        start = segment_id * SEGMENT_LENGTH_M

        end = min(
            start + SEGMENT_LENGTH_M,
            total_length
        )

        midpoint = (start + end) / 2

        while (

            leg_index < len(legs) - 1

            and midpoint >
                leg_start + legs[leg_index][2]

        ):

            leg_start += legs[leg_index][2]
            leg_index += 1

        a, b, leg_length = legs[leg_index]

        fraction = max(

            0.0,

            min(
                1.0,
                (midpoint - leg_start) / leg_length
            )

        )

        lon = a[0] + fraction * (b[0] - a[0])

        lat = a[1] + fraction * (b[1] - a[1])

        estimated_time = departure + timedelta(

            seconds=duration_s
            * midpoint / total_length

        )

        context = assess_daylight(
            lat, lon, estimated_time
        )

        phase_lengths[
            context["daylight_phase"]
        ] += end - start

        segments.append({

            "segment_id": segment_id,

            "start_m": round(start, 2),

            "end_m": round(end, 2),

            **context

        })

    arrival = departure + timedelta(
        seconds=duration_s
    )

    arrival_context = assess_daylight(

        points[-1][1],

        points[-1][0],

        arrival

    )

    encountered = {

        s["daylight_phase"]
        for s in segments

    }

    encountered.add(
        departure_context["daylight_phase"]
    )

    encountered.add(
        arrival_context["daylight_phase"]
    )

    return {

        "status": "evaluated",

        "departure": departure_context,

        "estimated_arrival": arrival_context,

        "route_phase":

            next(iter(encountered))

            if len(encountered) == 1

            else "mixed",

        "phases_encountered": sorted(encountered),

        "phase_distance_pct": {

            phase: round(

                100 * length / total_length, 2

            )

            for phase, length in phase_lengths.items()

        },

        "segments": segments,

        "limitations": [

            "Solar position is approximate",

            "Travel time is distributed proportionally to distance",

            "Weather and actual visibility are unverified",

            "Streetlight operation is unverified"

        ]

    }
