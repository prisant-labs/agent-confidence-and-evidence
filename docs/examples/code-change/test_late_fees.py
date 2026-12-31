import unittest
from datetime import date

from late_fees import fee

FRIDAY, MONDAY = date(2026, 11, 6), date(2026, 11, 9)


class LateFees(unittest.TestCase):
    def test_on_time_costs_nothing(self):
        self.assertEqual(fee(FRIDAY, FRIDAY), 0)

    def test_a_weekend_is_free(self):
        self.assertEqual(fee(FRIDAY, MONDAY), 50)

    def test_the_fee_has_a_limit(self):
        self.assertEqual(fee(FRIDAY, date(2027, 3, 1)), 1000)

    @unittest.skip("needs the list of public holidays")
    def test_a_public_holiday_is_free(self):
        self.assertEqual(fee(date(2026, 12, 24), date(2026, 12, 28)), 50)


if __name__ == "__main__":
    unittest.main()
