import unittest

from unittest.mock import AsyncMock, patch

from app.services.overpass_service import (
    OverpassService,
    OverpassError
)

from app.services.facility_service import (
    build_search_bounds,
    build_facility_query,
    parse_facilities,
    discover_facilities
)


NODE = {
    "type": "node",
    "id": 123,
    "lat": 22.55,
    "lon": 88.35,
    "tags": {
        "amenity": "hospital",
        "name": "Test Hospital"
    }
}

WAY = {
    "type": "way",
    "id": 456,
    "center": {
        "lat": 22.56,
        "lon": 88.36
    },
    "tags": {
        "healthcare": "pharmacy"
    }
}


class TestFacilityService(
    unittest.IsolatedAsyncioTestCase
):

    def test_bounds(self):
        bounds = build_search_bounds(22.55, 88.35)
        self.assertEqual(len(bounds), 4)
        self.assertLess(bounds[0], 22.55)
        self.assertGreater(bounds[2], 22.55)

    def test_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            build_search_bounds(100, 88.35)

    def test_query(self):
        query = build_facility_query(
            build_search_bounds(22.55, 88.35)
        )
        self.assertIn("hospital|police|pharmacy", query)
        self.assertIn("out center;", query)

    def test_node_parsing(self):
        facilities = parse_facilities([NODE])
        self.assertEqual(len(facilities), 1)
        self.assertEqual(
            facilities[0]["name"],
            "Test Hospital"
        )
        self.assertFalse(
            facilities[0]["availability_verified"]
        )

    def test_way_parsing(self):
        facilities = parse_facilities([WAY])
        self.assertEqual(len(facilities), 1)
        self.assertEqual(
            facilities[0]["coordinate_type"],
            "approximate_center"
        )
        self.assertEqual(
            facilities[0]["category"],
            "pharmacy"
        )

    def test_duplicate_osm_id(self):
        self.assertEqual(
            len(parse_facilities([NODE, NODE])),
            1
        )

    def test_malformed_elements(self):
        self.assertEqual(
            parse_facilities([None, {}, {"tags": []}]),
            []
        )

    def test_partial_response(self):
        with self.assertRaises(OverpassError):
            OverpassService.validate_response({
                "elements": [],
                "remark": "Query timed out"
            })

    async def test_cache_reuse(self):
        service = OverpassService()

        with patch.object(
            service,
            "_fetch",
            new=AsyncMock(
                return_value={"elements": [NODE]}
            )
        ) as provider:

            first = await service.query("test query")
            second = await service.query("test query")

            self.assertEqual(first, second)
            provider.assert_awaited_once()

    async def test_provider_failure(self):
        service = OverpassService()

        with patch.object(
            service,
            "_fetch",
            new=AsyncMock(
                side_effect=OverpassError("Test failure")
            )
        ):
            with self.assertRaises(OverpassError):
                await service.query("test query")

        self.assertEqual(len(service.cache), 0)

    async def test_discovery(self):

        with patch(
            "app.services.facility_service.overpass_service.query",
            new=AsyncMock(
                return_value={"elements": [NODE, WAY]}
            )
        ):
            result = await discover_facilities(
                22.55, 88.35
            )

        self.assertEqual(result["count"], 2)
        self.assertIn("attribution", result)


if __name__ == "__main__":
    unittest.main()
