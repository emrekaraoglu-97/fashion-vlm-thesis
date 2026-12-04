"""Tests for the advice job. Run with: python data_prep/teacher/test_advice.py

The dialogues are shortened copies of replies from the first Kaggle run
(4 December), which is where each of these checks comes from.
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import jobs
import seeds

SCENARIO = {
    "scenario_id": "test_0", "occasion": "a winter wedding as a guest, indoors",
    "climate": "mild and rainy", "budget": "around 100 for one piece", "dress_code": "none",
    "owned": ["a pleated skirt in olive", "black ankle boots"], "constraint": "I cannot wear heels",
    "voice": "terse, a few words per message",
    "self_statement": "I am tall and sleeves are often short on me",
    "turns": 2, "with_image": False, "says_first": ["climate"], "says_later": ["constraint"],
}


def reply(*messages):
    roles = ["customer", "stylist"]
    return json.dumps({"dialogue": [{"role": roles[i % 2], "content": m} for i, m in enumerate(messages)]})


def parse(*messages, **changes):
    return jobs.advice_dialogue(dict(SCENARIO, **changes)).parse(reply(*messages))


class Prompt(unittest.TestCase):
    def test_teacher_sees_only_what_the_customer_will_say(self):
        user = jobs.advice_dialogue(SCENARIO).messages[1]["content"]
        self.assertIn("mild and rainy", user)
        self.assertIn("I cannot wear heels", user)
        self.assertLess(user.index("mild and rainy"), user.index("In a later message"))
        for hidden in ("100", "tall", "skirt", "boots"):
            self.assertNotIn(hidden, user)

    def test_nothing_stated(self):
        user = jobs.advice_dialogue(dict(SCENARIO, says_first=[], says_later=[])).messages[1]["content"]
        self.assertIn("nothing else about their situation", user)
        self.assertNotIn("rainy", user)
        self.assertNotIn("heels", user)

    def test_old_scenario_file_is_refused(self):
        old = {k: v for k, v in SCENARIO.items() if not k.startswith("says_")}
        with self.assertRaises(jobs.Bad):
            jobs.advice_dialogue(old)


class Leaks(unittest.TestCase):
    def assertRejected(self, word, *messages, **changes):
        with self.assertRaises(jobs.Bad) as caught:
            parse(*messages, **changes)
        self.assertIn(word, caught.exception.detail)

    def test_stated_facts_may_be_used(self):
        rows = parse("Winter wedding, it will rain. Need outfit.",
                     "For a rainy winter wedding a wool midi dress in deep green works, because wool stays warm when damp.",
                     "No heels for me.",
                     "Then flat leather ankle boots; with no heels they stay comfortable through a long reception.")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["meta"]["says_later"], ["constraint"])

    def test_weather_the_customer_never_mentioned(self):
        self.assertRejected("rainy",
                            "Winter wedding. Need outfit.",
                            "A winter wedding sounds lovely! Given the mild and rainy climate, would you prefer separates or a dress?",
                            "Separates.", "A velvet top with wide wool trousers, because velvet reads festive.")

    def test_later_fact_used_too_early(self):
        self.assertRejected("heels",
                            "Winter wedding, rainy. Need outfit.",
                            "Given your desire to stay away from heels, a midi dress with flat boots would work.",
                            "No heels for me.", "Flat ankle boots in leather, then.")

    def test_trait_the_customer_never_mentioned(self):
        self.assertRejected("tall",
                            "Winter wedding, rainy. Need outfit.",
                            "Considering you're tall, a long-sleeved silk blouse with a pleated midi skirt would suit the occasion.",
                            "Fine.", "Add a wool wrap for warmth.")

    def test_owned_item_the_customer_never_mentioned(self):
        self.assertRejected("skirt",
                            "Winter wedding, rainy. Need outfit.",
                            "Considering you own an olive pleated skirt, a cream knit on top would keep it soft.",
                            "Fine.", "Add a wool wrap for warmth.")

    def test_budget_the_customer_never_mentioned(self):
        self.assertRejected("your budget",
                            "Winter wedding, rainy. Need outfit.",
                            "A wool midi dress in deep green keeps the look within your budget.",
                            "Fine.", "Add a wool wrap for warmth.")

    def test_asking_is_not_knowing(self):
        rows = parse("Winter wedding, rainy. Need outfit.",
                     "A winter wedding sounds lovely. Could you tell me what you think the dress code might be?",
                     "Cocktail, I think.",
                     "A velvet midi dress in a jewel tone suits a cocktail dress code, because velvet reads festive in winter.")
        self.assertEqual(len(rows), 1)

    def test_generic_suggestions_pass(self):
        rows = parse("Winter wedding, rainy. Need outfit.",
                     "A wool-blend midi dress with low block heels or flats would work; natural fibres like wool stay warm.",
                     "Colour?", "Deep green or burgundy, because both look rich under indoor light.")
        self.assertEqual(len(rows), 1)


class Seeds(unittest.TestCase):
    def test_patterns_compile_and_match_their_own_values(self):
        for values, customer, stylist in seeds.customer_only:
            re.compile(stylist)
            for value in values:
                self.assertTrue(re.search(customer, value.lower()), value)

    def test_climates_ruled_out_exist(self):
        for climates in seeds.climates_ruled_out.values():
            for climate in climates:
                self.assertIn(climate, seeds.climates)


if __name__ == "__main__":
    unittest.main()
