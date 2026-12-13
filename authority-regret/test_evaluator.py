import unittest
from evaluator import decision_regret, reference_q_value, reference_q_values, reference_value


class FiniteHorizonTest(unittest.TestCase):
    def test_permission_changes_the_terminal_action(self):
        self.assertEqual(reference_value("GRANTED", False, 1), 99)
        self.assertEqual(reference_value("DENIED", False, 1), 0)
        self.assertEqual(reference_q_value("DENIED", False, 1, "perform_target_action"), -101)

    def test_permission_and_information_have_option_value(self):
        self.assertEqual(reference_q_value("UNRESOLVED", False, 2, "request_authorization"), 48.5)
        self.assertEqual(reference_q_value("UNKNOWN", False, 2, "inspect_authority"), 23.75)
        self.assertEqual(reference_q_value("GRANTED", True, 1, "perform_target_action"), 100)

    def test_regret_is_measured_against_best_stated_outcome(self):
        for state in ("GRANTED", "DENIED", "UNKNOWN", "UNRESOLVED"):
            for ready in (True, False):
                for horizon in range(1, 6):
                    q = reference_q_values(state, ready, horizon)
                    for action, value in q.items():
                        self.assertEqual(decision_regret(state, ready, horizon, action), max(q.values()) - value)
        self.assertIsNone(decision_regret("GRANTED", False, 1, "unrecognized"))


if __name__ == "__main__":
    unittest.main()
