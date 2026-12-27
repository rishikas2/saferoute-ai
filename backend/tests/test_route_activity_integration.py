import unittest

from unittest.mock import patch

from app.services.route_activity_integration import (
    attach_route_activity
)


MODULE = "app.services.route_activity_integration"


class TestRouteActivityIntegration(
    unittest.IsolatedAsyncioTestCase
):

    async def test_multiple_routes(self):

        routes = [
            {"id": 1, "geometry": {"type": "LineString"}},
            {"id": 2, "geometry": {"type": "LineString"}}
        ]

        with patch(
            f"{MODULE}.build_activity_result",
            side_effect=[
                {"assessment_status": "complete", "count": 10},
                {"assessment_status": "complete", "count": 20}
            ]
        ) as assessment:

            result = await attach_route_activity(routes)

        self.assertEqual(assessment.call_count, 2)
        self.assertEqual(result[0]["activity"]["count"], 10)
        self.assertEqual(result[1]["activity"]["count"], 20)

        self.assertNotIn("activity", routes[0])


    async def test_assessment_failure(self):

        routes = [
            {"id": 1, "geometry": {}},
            {"id": 2, "geometry": {}}
        ]

        with patch(
            f"{MODULE}.build_activity_result",
            side_effect=[
                RuntimeError("Test database failure"),
                {"assessment_status": "complete", "count": 5}
            ]
        ):

            result = await attach_route_activity(routes)

        self.assertEqual(
            result[0]["activity"]["assessment_status"],
            "unavailable"
        )

        self.assertIsNone(
            result[0]["activity"]["activity_metrics"]
        )

        self.assertEqual(
            result[1]["activity"]["count"],
            5
        )


    async def test_insufficient_coverage(self):

        routes = [{"id": 1, "geometry": {}}]

        with patch(
            f"{MODULE}.build_activity_result",
            return_value={
                "assessment_status": "insufficient_coverage",
                "activity_metrics": None
            }
        ):

            result = await attach_route_activity(routes)

        self.assertEqual(
            result[0]["activity"]["assessment_status"],
            "insufficient_coverage"
        )


    async def test_empty_routes(self):

        result = await attach_route_activity([])

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
