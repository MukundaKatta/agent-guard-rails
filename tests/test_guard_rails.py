"""Unit tests for agent_guard_rails.

Uses only the Python standard library (``unittest``) so the suite runs with
no third-party dependencies::

    python3 -m unittest discover -s tests
"""

import unittest

from agent_guard_rails import (
    Violation,
    GuardResult,
    GuardRailsResult,
    GuardRails,
    check,
    MaxLength,
    MinLength,
    RequiredPhrase,
    ForbiddenPhrase,
    MatchesRegex,
    NoRegex,
    CustomGuard,
    AllOfGuard,
    AnyOfGuard,
    NotGuard,
)


class TestMaxLength(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(MaxLength(100).check("hello").ok)

    def test_fail(self):
        self.assertFalse(MaxLength(3).check("hello").ok)

    def test_exact_boundary(self):
        self.assertTrue(MaxLength(5).check("hello").ok)

    def test_violation_message(self):
        r = MaxLength(3).check("hello")
        self.assertIn("5", r.violations[0].message)

    def test_name(self):
        self.assertIn("100", MaxLength(100).name)

    def test_empty_string(self):
        self.assertTrue(MaxLength(0).check("").ok)


class TestMinLength(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(MinLength(3).check("hello").ok)

    def test_fail(self):
        self.assertFalse(MinLength(10).check("hello").ok)

    def test_exact_boundary(self):
        self.assertTrue(MinLength(5).check("hello").ok)

    def test_violation_message(self):
        r = MinLength(10).check("hello")
        self.assertIn("5", r.violations[0].message)

    def test_empty_string_fails(self):
        self.assertFalse(MinLength(1).check("").ok)


class TestRequiredPhrase(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(RequiredPhrase("DONE").check("Task is DONE").ok)

    def test_fail(self):
        self.assertFalse(RequiredPhrase("DONE").check("not finished").ok)

    def test_case_insensitive_default(self):
        self.assertTrue(RequiredPhrase("done").check("TASK DONE").ok)

    def test_case_sensitive(self):
        self.assertFalse(
            RequiredPhrase("DONE", case_sensitive=True).check("task done").ok
        )

    def test_violation_message(self):
        r = RequiredPhrase("DONE").check("nope")
        self.assertIn("DONE", r.violations[0].message)


class TestForbiddenPhrase(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(ForbiddenPhrase("sorry").check("Here is the answer.").ok)

    def test_fail(self):
        self.assertFalse(ForbiddenPhrase("sorry").check("I am sorry but I cannot.").ok)

    def test_case_insensitive_default(self):
        self.assertFalse(ForbiddenPhrase("sorry").check("SORRY for that").ok)

    def test_case_sensitive(self):
        self.assertTrue(
            ForbiddenPhrase("SORRY", case_sensitive=True).check("sorry about that").ok
        )


class TestMatchesRegex(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(MatchesRegex(r"\d+").check("answer is 42").ok)

    def test_fail(self):
        self.assertFalse(MatchesRegex(r"\d+").check("no digits here").ok)

    def test_violation_present(self):
        r = MatchesRegex(r"\d+").check("no digits")
        self.assertTrue(r.violations)

    def test_flags_override(self):
        # flags=0 disables the default IGNORECASE; exact case still matches.
        self.assertTrue(MatchesRegex(r"hello", flags=0).check("hello world").ok)

    def test_default_ignorecase(self):
        self.assertTrue(MatchesRegex(r"hello").check("HELLO world").ok)


class TestNoRegex(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(NoRegex(r"ABORT").check("continue working").ok)

    def test_fail(self):
        self.assertFalse(NoRegex(r"ABORT").check("ABORT task").ok)

    def test_violation_message_contains_match(self):
        r = NoRegex(r"ABORT").check("ABORT task")
        self.assertIn("ABORT", r.violations[0].message)


class TestCustomGuard(unittest.TestCase):
    def test_true(self):
        self.assertTrue(CustomGuard(lambda t: True).check("anything").ok)

    def test_false(self):
        self.assertFalse(CustomGuard(lambda t: False).check("anything").ok)

    def test_none_is_ok(self):
        self.assertTrue(CustomGuard(lambda t: None).check("anything").ok)

    def test_string_is_failure_message(self):
        r = CustomGuard(lambda t: "bad output").check("x")
        self.assertFalse(r.ok)
        self.assertIn("bad output", r.violations[0].message)

    def test_returns_guard_result(self):
        g = CustomGuard(
            lambda t: GuardResult(ok=False, violations=[Violation("c", "msg")])
        )
        self.assertFalse(g.check("x").ok)

    def test_exception_is_caught(self):
        r = CustomGuard(lambda t: 1 / 0).check("x")
        self.assertFalse(r.ok)
        self.assertIn("division by zero", r.violations[0].message)

    def test_custom_name(self):
        self.assertEqual(CustomGuard(lambda t: True, name="my_check").name, "my_check")

    def test_receives_text(self):
        seen = {}

        def fn(t):
            seen["text"] = t
            return True

        CustomGuard(fn).check("payload")
        self.assertEqual(seen["text"], "payload")


class TestCombinators(unittest.TestCase):
    def test_all_of_pass(self):
        self.assertTrue(AllOfGuard([MaxLength(100), MinLength(1)]).check("hello").ok)

    def test_all_of_fail_one(self):
        self.assertFalse(AllOfGuard([MaxLength(3), MinLength(1)]).check("hello").ok)

    def test_all_of_multiple_violations(self):
        g = AllOfGuard([MaxLength(3), RequiredPhrase("DONE")])
        self.assertEqual(len(g.check("hello world").violations), 2)

    def test_any_of_pass_one(self):
        self.assertTrue(AnyOfGuard([MaxLength(3), MaxLength(100)]).check("hello").ok)

    def test_any_of_all_fail(self):
        self.assertFalse(AnyOfGuard([MaxLength(1), MaxLength(2)]).check("hello").ok)

    def test_not_guard_passes_when_inner_fails(self):
        # hello > 1 char so MaxLength(1) fails -> Not passes.
        self.assertTrue(NotGuard(MaxLength(1)).check("hello").ok)

    def test_not_guard_fails_when_inner_passes(self):
        self.assertFalse(NotGuard(MaxLength(100)).check("hello").ok)

    def test_operator_and(self):
        g = MaxLength(100) & MinLength(1)
        self.assertIsInstance(g, AllOfGuard)
        self.assertTrue(g.check("hello").ok)

    def test_operator_or(self):
        g = MaxLength(3) | MaxLength(100)
        self.assertIsInstance(g, AnyOfGuard)
        self.assertTrue(g.check("hello").ok)

    def test_operator_invert(self):
        self.assertIsInstance(~MaxLength(1), NotGuard)


class TestGuardRails(unittest.TestCase):
    def test_all_pass(self):
        self.assertTrue(GuardRails([MaxLength(100), MinLength(1)]).check("hello").ok)

    def test_single_violation(self):
        r = GuardRails([MaxLength(3)]).check("hello")
        self.assertFalse(r.ok)
        self.assertEqual(len(r.violations), 1)

    def test_multiple_violations(self):
        r = GuardRails([MaxLength(3), RequiredPhrase("DONE")]).check("hello world")
        self.assertEqual(r.violation_count, 2)

    def test_failed_rules(self):
        r = GuardRails([MaxLength(3)]).check("hello")
        self.assertEqual(len(r.failed_rules), 1)
        self.assertIn("MaxLength(3)", r.failed_rules)

    def test_bool(self):
        self.assertTrue(bool(GuardRails([MaxLength(100)]).check("hello")))

    def test_repr(self):
        r = GuardRails([MaxLength(3)]).check("hi")
        self.assertIn("GuardRailsResult", repr(r))

    def test_add(self):
        rails = GuardRails([MaxLength(100)])
        rails.add(MinLength(1))
        self.assertEqual(len(rails), 2)

    def test_len(self):
        self.assertEqual(len(GuardRails([MaxLength(100), MinLength(1)])), 2)

    def test_constructor_copies_guard_list(self):
        # GuardRails should not be coupled to the caller's list object.
        src = [MaxLength(100)]
        rails = GuardRails(src)
        src.append(MinLength(1))
        self.assertEqual(len(rails), 1)

    def test_result_text_preserved(self):
        r = GuardRails([MaxLength(100)]).check("hello")
        self.assertEqual(r.text, "hello")


class TestModuleHelpers(unittest.TestCase):
    def test_module_check_pass(self):
        self.assertTrue(check("hello world", MaxLength(100), MinLength(1)).ok)

    def test_module_check_fail(self):
        self.assertFalse(check("hello", MaxLength(3)).ok)

    def test_module_check_no_guards_is_ok(self):
        self.assertTrue(check("anything").ok)


class TestViolation(unittest.TestCase):
    def test_str(self):
        v = Violation("rule", "message")
        self.assertIn("rule", str(v))
        self.assertIn("message", str(v))


class TestGuardResult(unittest.TestCase):
    def test_bool_true(self):
        self.assertTrue(bool(GuardResult(ok=True)))

    def test_bool_false(self):
        self.assertFalse(bool(GuardResult(ok=False)))


if __name__ == "__main__":
    unittest.main()
