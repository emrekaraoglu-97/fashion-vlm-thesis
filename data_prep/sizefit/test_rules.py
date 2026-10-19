"""Tests for the lookup rule. Run with: python data_prep/sizefit/test_rules.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import charts
from rules import CODES, recommend


def chart(brand, garment):
    for b, c in charts.all_charts():
        if b == brand and c["garment"] == garment:
            return c
    raise KeyError(f"{brand} / {garment}")


# Fixtures by what they are useful for.
RUNS_SMALL = chart("Ferrowick & Dale", "wrap dress")       # US 0-16, cm, UK aliases
TRUE = chart("Marlo Quince", "shirt dress")                # UK 6-18, cm, EU aliases
RUNS_LARGE = chart("Hollowbeck", "tailored jacket")        # EU 34-46, cm
NO_NOTE = chart("Hollowbeck", "pleated trousers")          # EU 34-44, waist and hips
STRETCH = chart("Tessaline", "knit dress")                 # XS-XL, US aliases "0/2" etc.
RELAXED = chart("Ondra Studio", "boxy tee")                # XS-XXL, chest and waist
JEANS = chart("Birchmoor Denim", "straight-leg jeans")     # waist 24-34, inches
BOOTS = chart("Pellam & Voss", "leather ankle boots")      # EU 36-42, runs small, US aliases
RUNNERS = chart("Dunmore Street", "trail runners")         # US 7-12 with halves, runs large


class ChartData(unittest.TestCase):
    def test_charts_are_well_formed(self):
        charts.check_charts()


class InRange(unittest.TestCase):
    def test_usual_size_in_chart_system(self):
        r = recommend(TRUE, {"usual": ("uk", "12")})
        self.assertEqual((r.code, r.size, r.evidence), ("in_range", "12", "usual"))

    def test_measurements_in_one_size(self):
        r = recommend(TRUE, {"measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertEqual((r.code, r.size), ("in_range", "12"))
        self.assertEqual(r.matched, {"bust": "12", "waist": "12", "hips": "12"})

    def test_subset_of_measurements_is_enough(self):
        r = recommend(TRUE, {"measurements": {"hips": 98}})
        self.assertEqual((r.code, r.size), ("in_range", "12"))

    def test_alias_lookup(self):
        r = recommend(TRUE, {"usual": ("eu", "40")})
        self.assertEqual((r.code, r.size, r.evidence), ("in_range", "12", "alias"))

    def test_alias_with_two_labels_per_size(self):
        r = recommend(STRETCH, {"usual": ("us", "6")})
        self.assertEqual((r.code, r.size, r.evidence), ("in_range", "S", "alias"))

    def test_stretch_note_does_not_move_a_clean_match(self):
        r = recommend(STRETCH, {"measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertEqual((r.code, r.size), ("in_range", "M"))

    def test_relaxed_note_without_fitted_preference(self):
        r = recommend(RELAXED, {"usual": ("letters", "M")})
        self.assertEqual((r.code, r.size), ("in_range", "M"))

    def test_shoe_foot_length(self):
        r = recommend(RUNNERS, {"measurements": {"foot_length": 26.5}})
        self.assertEqual(r.base, "8.5")
        r = recommend(RUNNERS, {"measurements": {"foot_length": 29.3}})
        self.assertEqual(r.base, "12")


class BetweenSizes(unittest.TestCase):
    def test_default_is_up(self):
        r = recommend(NO_NOTE, {"measurements": {"waist": 70, "hips": 100}})
        self.assertEqual((r.code, r.size, r.between), ("between_sizes_up", "40", ("38", "40")))

    def test_runs_small_goes_up_without_a_second_step(self):
        r = recommend(RUNS_SMALL, {"measurements": {"bust": 92, "hips": 104}})
        self.assertEqual((r.code, r.size), ("between_sizes_up", "10"))

    def test_stretch_goes_down(self):
        r = recommend(STRETCH, {"measurements": {"bust": 92, "waist": 74, "hips": 104}})
        self.assertEqual((r.code, r.size, r.between), ("between_sizes_down", "M", ("M", "L")))

    def test_relaxed_goes_down(self):
        r = recommend(RELAXED, {"measurements": {"chest": 98, "waist": 80}})
        self.assertEqual((r.code, r.size), ("between_sizes_down", "M"))

    def test_runs_large_goes_down(self):
        r = recommend(RUNS_LARGE, {"measurements": {"bust": 92, "waist": 80, "hips": 100}})
        self.assertEqual((r.code, r.size), ("between_sizes_down", "40"))

    def test_two_sizes_apart_goes_to_the_larger_even_with_stretch(self):
        r = recommend(STRETCH, {"measurements": {"bust": 86, "hips": 104}})
        self.assertEqual((r.code, r.size), ("between_sizes_up", "L"))

    def test_half_size_not_on_chart(self):
        r = recommend(BOOTS, {"usual": ("shoe_eu", "38.5")})
        self.assertEqual((r.code, r.size, r.between), ("between_sizes_up", "39", ("38", "39")))
        r = recommend(RUNNERS, {"usual": ("shoe_eu", "43.5")})
        self.assertEqual((r.code, r.size), ("between_sizes_down", "9.5"))


class FitNotes(unittest.TestCase):
    def test_runs_small_from_usual_size(self):
        r = recommend(RUNS_SMALL, {"usual": ("us", "8")})
        self.assertEqual((r.code, r.size, r.base), ("size_up_runs_small", "10", "8"))

    def test_runs_small_from_measurements(self):
        r = recommend(RUNS_SMALL, {"measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertEqual((r.code, r.size, r.base), ("size_up_runs_small", "10", "8"))

    def test_runs_small_from_alias(self):
        r = recommend(BOOTS, {"usual": ("shoe_us", "7.5")})
        self.assertEqual((r.code, r.size, r.base), ("size_up_runs_small", "39", "38"))

    def test_runs_large(self):
        r = recommend(RUNS_LARGE, {"usual": ("eu", "40")})
        self.assertEqual((r.code, r.size, r.base), ("size_down_runs_large", "38", "40"))

    def test_relaxed_with_fitted_preference(self):
        r = recommend(RELAXED, {"usual": ("letters", "M"), "wants_fitted": True})
        self.assertEqual((r.code, r.size, r.base), ("size_down_runs_large", "S", "M"))

    def test_fitted_preference_at_the_smallest_size_stays_in_range(self):
        r = recommend(RELAXED, {"usual": ("letters", "XS"), "wants_fitted": True})
        self.assertEqual((r.code, r.size), ("in_range", "XS"))

    def test_fitted_preference_is_ignored_on_other_charts(self):
        r = recommend(TRUE, {"usual": ("uk", "12"), "wants_fitted": True})
        self.assertEqual((r.code, r.size), ("in_range", "12"))


class OutOfRange(unittest.TestCase):
    def test_measurements_above_chart(self):
        r = recommend(TRUE, {"measurements": {"bust": 114, "waist": 96, "hips": 120}})
        self.assertEqual((r.code, r.size), ("out_of_range_too_large", None))
        self.assertEqual(r.matched["bust"], "above")

    def test_one_measurement_above_is_enough(self):
        r = recommend(TRUE, {"measurements": {"bust": 92, "hips": 120}})
        self.assertEqual(r.code, "out_of_range_too_large")

    def test_measurements_below_chart(self):
        r = recommend(JEANS, {"measurements": {"waist": 22, "hips": 31}})
        self.assertEqual((r.code, r.size), ("out_of_range_too_small", None))

    def test_usual_size_above_chart(self):
        r = recommend(RUNS_SMALL, {"usual": ("us", "18")})
        self.assertEqual((r.code, r.size), ("out_of_range_too_large", None))

    def test_usual_size_below_chart(self):
        r = recommend(TRUE, {"usual": ("uk", "4")})
        self.assertEqual((r.code, r.size), ("out_of_range_too_small", None))

    def test_alias_above_chart(self):
        r = recommend(RUNS_SMALL, {"usual": ("uk", "22")})
        self.assertEqual(r.code, "out_of_range_too_large")

    def test_letter_beyond_chart(self):
        r = recommend(RELAXED, {"usual": ("letters", "3XL")})
        self.assertEqual(r.code, "out_of_range_too_large")
        r = recommend(RELAXED, {"usual": ("letters", "XXS")})
        self.assertEqual(r.code, "out_of_range_too_small")

    def test_runs_small_at_the_top_of_the_chart(self):
        r = recommend(RUNS_SMALL, {"usual": ("us", "16")})
        self.assertEqual((r.code, r.size, r.base), ("out_of_range_too_large", None, "16"))

    def test_runs_large_at_the_bottom_of_the_chart(self):
        r = recommend(RUNS_LARGE, {"measurements": {"bust": 80, "waist": 63, "hips": 87}})
        self.assertEqual((r.code, r.size, r.base), ("out_of_range_too_small", None, "34"))


class NeedMoreInfo(unittest.TestCase):
    def test_usual_size_in_a_system_the_chart_cannot_convert(self):
        r = recommend(RUNS_LARGE, {"usual": ("uk", "12")})
        self.assertEqual((r.code, r.size), ("need_more_info", None))
        self.assertEqual(r.ask_for, ["bust", "waist", "hips"])

    def test_letters_against_a_numeric_chart(self):
        r = recommend(TRUE, {"usual": ("letters", "M")})
        self.assertEqual(r.code, "need_more_info")

    def test_nothing_given(self):
        self.assertEqual(recommend(TRUE, {}).code, "need_more_info")

    def test_measurement_the_chart_does_not_use(self):
        r = recommend(JEANS, {"measurements": {"bust": 90}})
        self.assertEqual((r.code, r.ask_for), ("need_more_info", ["waist", "hips"]))

    def test_unparseable_label(self):
        self.assertEqual(recommend(TRUE, {"usual": ("uk", "medium")}).code, "need_more_info")


class Conflict(unittest.TestCase):
    def test_measurements_win_over_usual_size(self):
        r = recommend(TRUE, {"usual": ("uk", "14"), "measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertEqual((r.code, r.size, r.conflict), ("in_range", "12", True))

    def test_agreeing_usual_size_is_not_a_conflict(self):
        r = recommend(TRUE, {"usual": ("uk", "12"), "measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertFalse(r.conflict)

    def test_usual_size_inside_the_between_pair_is_not_a_conflict(self):
        r = recommend(NO_NOTE, {"usual": ("eu", "38"), "measurements": {"waist": 70, "hips": 100}})
        self.assertEqual((r.code, r.conflict), ("between_sizes_up", False))

    def test_unconvertible_usual_size_cannot_conflict(self):
        r = recommend(RUNS_LARGE, {"usual": ("uk", "12"), "measurements": {"bust": 92, "waist": 76, "hips": 100}})
        self.assertEqual((r.code, r.conflict), ("size_down_runs_large", False))

    def test_conflict_survives_the_fit_note(self):
        r = recommend(RUNS_SMALL, {"usual": ("uk", "16"), "measurements": {"bust": 92, "waist": 74, "hips": 98}})
        self.assertEqual((r.code, r.size, r.base, r.conflict), ("size_up_runs_small", "10", "8", True))


class EveryCodeIsCovered(unittest.TestCase):
    def test_all_codes_appear_in_this_file(self):
        with open(__file__, encoding="utf-8") as f:
            text = f.read()
        for code in CODES:
            self.assertIn(f'"{code}"', text, code)


if __name__ == "__main__":
    unittest.main()
