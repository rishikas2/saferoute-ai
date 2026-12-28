import unittest

from app.services.road_matching_service import (
    classify_match,
    validate_geometry
)


class RoadMatchingTests(unittest.TestCase):

    def test_clear_match(self):

        self.assertEqual(

            classify_match([
                {"mean_distance_m": 1.0},
                {"mean_distance_m": 6.0}
            ]),

            "matched"

        )

    def test_ambiguous_parallel_roads(self):

        self.assertEqual(

            classify_match([
                {"mean_distance_m": 1.0},
                {"mean_distance_m": 2.0}
            ]),

            "ambiguous"

        )

    def test_distant_road(self):

        self.assertEqual(

            classify_match([
                {"mean_distance_m": 12.0}
            ]),

            "unmatched"

        )

    def test_no_candidates(self):

        self.assertEqual(

            classify_match([]),

            "unmatched"

        )

    def test_invalid_coordinates(self):

        with self.assertRaises(ValueError):

            validate_geometry({

                "type": "LineString",

                "coordinates": [
                    [200, 20],
                    [85, 20]
                ]

            })

    def test_duplicate_coordinates(self):

        geometry = validate_geometry({

            "type": "LineString",

            "coordinates": [
                [80, 12],
                [80, 12],
                [80.01, 12.01]
            ]

        })

        self.assertEqual(
            len(geometry["coordinates"]),
            2
        )

    def test_zero_length_route(self):

        with self.assertRaises(ValueError):

            validate_geometry({

                "type": "LineString",

                "coordinates": [
                    [80, 12],
                    [80, 12]
                ]

            })


if __name__ == "__main__":

    unittest.main()
