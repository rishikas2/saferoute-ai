import unittest

from unittest.mock import AsyncMock, patch

from app.services.ors_extended_service import (
    validate_coordinate,
    get_walking_matrix,
    rank_reachable_destinations,
    snap_walking_locations,
    generate_hazard_avoiding_routes,
    ORSResponseError
)


MODULE = "app.services.ors_extended_service"

ORIGIN = [88.3500, 22.5500]

DESTINATIONS = [
    [88.3639, 22.5726],
    [88.3570, 22.5590]
]

POLYGON = {
    "type": "Polygon",
    "coordinates": [[
        [88.3509, 22.5509],
        [88.3511, 22.5509],
        [88.3511, 22.5511],
        [88.3509, 22.5511],
        [88.3509, 22.5509]
    ]]
}

ROUTE_RESPONSE = {
    "features": [{
        "geometry": {
            "type": "LineString",
            "coordinates": [
                ORIGIN,
                DESTINATIONS[0]
            ]
        },
        "properties": {
            "summary": {
                "distance": 3882.9,
                "duration": 2795.7
            }
        }
    }]
}


class TestORSExtendedService(
    unittest.IsolatedAsyncioTestCase
):

    def test_valid_coordinates(self):

        self.assertEqual(
            validate_coordinate(ORIGIN),
            ORIGIN
        )


    def test_invalid_coordinates(self):

        for point in (
            [200, 22],
            [88, 100],
            [float("nan"), 22],
            [True, 22],
            None
        ):
            with self.assertRaises(ValueError):
                validate_coordinate(point)


    async def test_matrix_success(self):

        mock_response = {
            "distances": [[3882.89, 1636.94]],
            "durations": [[2795.65, 1178.59]]
        }

        with patch(
            f"{MODULE}._post",
            new=AsyncMock(return_value=mock_response)
        ) as provider:

            results = await get_walking_matrix(
                ORIGIN,
                DESTINATIONS
            )

        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["reachable"])

        provider.assert_awaited_once()

        endpoint, payload = provider.call_args.args

        self.assertEqual(
            endpoint,
            "matrix/foot-walking"
        )

        self.assertEqual(payload["sources"], [0])
        self.assertEqual(payload["destinations"], [1, 2])


    async def test_unreachable_destination(self):

        with patch(
            f"{MODULE}._post",
            new=AsyncMock(return_value={
                "distances": [[3882.89, None]],
                "durations": [[2795.65, None]]
            })
        ):

            results = await get_walking_matrix(
                ORIGIN,
                DESTINATIONS
            )

        self.assertFalse(results[1]["reachable"])

        self.assertEqual(
            len(rank_reachable_destinations(results)),
            1
        )


    async def test_matrix_invalid_dimensions(self):

        with patch(
            f"{MODULE}._post",
            new=AsyncMock(return_value={
                "distances": [[100]],
                "durations": [[90]]
            })
        ):

            with self.assertRaises(ORSResponseError):
                await get_walking_matrix(
                    ORIGIN,
                    DESTINATIONS
                )


    def test_network_time_ranking(self):

        results = [
            {
                "index": 0,
                "distance_m": 900,
                "duration_seconds": 900,
                "reachable": True
            },
            {
                "index": 1,
                "distance_m": 1100,
                "duration_seconds": 800,
                "reachable": True
            }
        ]

        ranked = rank_reachable_destinations(results)

        self.assertEqual(ranked[0]["index"], 1)


    async def test_snap_success(self):

        with patch(
            f"{MODULE}._post",
            new=AsyncMock(return_value={
                "locations": [{
                    "location": [88.350173, 22.549957],
                    "name": "Test Road",
                    "snapped_distance": 18.43
                }]
            })
        ):

            results = await snap_walking_locations(
                [ORIGIN]
            )

        self.assertTrue(results[0]["matched"])

        self.assertEqual(
            results[0]["snapped_distance_m"],
            18.43
        )


    async def test_snap_unmatched(self):

        with patch(
            f"{MODULE}._post",
            new=AsyncMock(return_value={
                "locations": [None]
            })
        ):

            results = await snap_walking_locations(
                [ORIGIN]
            )

        self.assertFalse(results[0]["matched"])
        self.assertIsNone(results[0]["location"])


    async def test_verified_avoidance(self):

        with (
            patch(
                f"{MODULE}._post",
                new=AsyncMock(
                    return_value=ROUTE_RESPONSE
                )
            ),
            patch(
                f"{MODULE}.validate_polygon_geometry",
                return_value=POLYGON
            ),
            patch(
                f"{MODULE}.route_intersects_polygon",
                return_value=False
            )
        ):

            routes = await generate_hazard_avoiding_routes(
                ORIGIN,
                DESTINATIONS[0],
                POLYGON
            )

        self.assertEqual(len(routes), 1)
        self.assertTrue(routes[0]["avoidance_verified"])


    async def test_reject_intersecting_route(self):

        with (
            patch(
                f"{MODULE}._post",
                new=AsyncMock(
                    return_value=ROUTE_RESPONSE
                )
            ),
            patch(
                f"{MODULE}.validate_polygon_geometry",
                return_value=POLYGON
            ),
            patch(
                f"{MODULE}.route_intersects_polygon",
                return_value=True
            )
        ):

            routes = await generate_hazard_avoiding_routes(
                ORIGIN,
                DESTINATIONS[0],
                POLYGON
            )

        self.assertEqual(routes, [])


if __name__ == "__main__":
    unittest.main()
