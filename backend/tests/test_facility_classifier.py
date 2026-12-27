import unittest

from app.services.facility_classifier import (
    classify_facility
)


class TestFacilityClassifier(unittest.TestCase):

    def test_hospital(self):

        result = classify_facility({
            "amenity": "hospital",
            "healthcare": "hospital"
        })

        self.assertEqual(result["category"], "hospital")
        self.assertEqual(result["classification_status"], "mapped")

    def test_police(self):

        result = classify_facility({
            "amenity": "police"
        })

        self.assertEqual(result["category"], "police")

    def test_pharmacy(self):

        result = classify_facility({
            "amenity": "pharmacy"
        })

        self.assertEqual(result["category"], "pharmacy")

    def test_conflicting_tags(self):

        result = classify_facility({
            "amenity": "hospital",
            "healthcare": "clinic"
        })

        self.assertEqual(
            result["classification_status"],
            "needs_review"
        )

    def test_suspicious_police_name(self):

        result = classify_facility({
            "amenity": "hospital",
            "name": "Commissioner of Police office"
        })

        self.assertEqual(
            result["classification_status"],
            "needs_review"
        )

    def test_clinic_not_hospital(self):

        result = classify_facility({
            "amenity": "clinic"
        })

        self.assertIsNone(result["category"])

    def test_restricted_access(self):

        result = classify_facility({
            "amenity": "hospital",
            "access": "private"
        })

        self.assertEqual(
            result["classification_status"],
            "needs_review"
        )


if __name__ == "__main__":
    unittest.main()
