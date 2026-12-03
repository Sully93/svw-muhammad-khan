import base64
import unittest

from weather_stations.station_lookup import station_query


class StationQueryTest(unittest.TestCase):
    def test_station_input_only_changes_the_literal(self):
        template = station_query("KSEA")
        for name in ["Seattle-Tacoma", "O'Hare", "JFK; other table", "San José"]:
            encoded = base64.b64encode(name.encode()).decode()
            self.assertEqual(station_query(name), template.replace("S1NFQQ==", encoded))

    def test_blank_and_punctuation_only_input_are_rejected(self):
        for term in ("", " ", "..", "x" * 101):
            with self.assertRaises(ValueError):
                station_query(term)
