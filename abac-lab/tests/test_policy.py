import itertools
import unittest
import json
from pathlib import Path
from policy import can_access, allowed_statuses


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.rules = json.loads(Path(__file__).with_name("policy_fixture.json").read_text())

    def test_access_matrix(self):
        users = [
            {"role": "manager", "work_type": "plumbing", "district": None},
            {"role": "worker", "work_type": "plumbing", "district": "central"},
            {"role": "inspector", "work_type": None, "district": "central"},
        ]
        for user, work, district, status, action in itertools.product(
            users, ("plumbing", "electrical"), ("central", "north", "south"),
            ("created", "in_progress", "completed", "confirmed"),
            ("view", "in_progress", "completed", "confirmed", "delete"),
        ):
            row = {"work_type": work, "district": district, "status": status}
            role = user["role"]
            expected = False
            if role == "manager":
                expected = work == "plumbing" and action == "view"
            elif role == "worker" and work == "plumbing" and district == "central":
                expected = action == "view" or (status, action) in (("created", "in_progress"), ("in_progress", "completed"))
            elif role == "inspector" and district == "central" and status == "completed":
                expected = action in ("view", "confirmed")
            with self.subTest(user=user, row=row, action=action):
                self.assertEqual(can_access(user, row, action, self.rules), expected)
                if action in ("in_progress", "completed", "confirmed"):
                    self.assertEqual(action in allowed_statuses(user, row, self.rules), expected)

    def test_missing_attributes_and_unknown_role_deny(self):
        row = {"work_type": "plumbing", "district": "central", "status": "completed"}
        for user in (None, {}, {"role": "admin"}, {"role": "worker"}, {"role": "manager"}, {"role": "inspector"}):
            self.assertFalse(can_access(user, row, "view", self.rules))

    def test_changed_rules_change_permissions(self):
        user = {"role": "worker", "work_type": "plumbing", "district": "central"}
        row = {"work_type": "plumbing", "district": "central", "status": "created"}
        self.assertTrue(can_access(user, row, "view", self.rules))
        self.rules[1]["enabled"] = False
        self.assertFalse(can_access(user, row, "view", self.rules))
        self.assertEqual(allowed_statuses(user, row, self.rules), [])
        self.assertFalse(can_access(user, row, "view", []))

    def test_new_attributes_need_no_role_branch(self):
        rule = {"name": "new", "action": "view", "enabled": True, "conditions": [
            {"left": {"subject": "clearance"}, "op": "eq", "right": {"object": "clearance"}},
            {"left": {"subject": "team"}, "op": "in", "right": {"value": ["a", "b"]}},
        ]}
        user = {"role": "new-role", "attributes": {"clearance": "local", "team": "a"}}
        row = {"attributes": {"clearance": "local"}}
        self.assertTrue(can_access(user, row, "view", [rule]))
        user["attributes"]["clearance"] = "other"
        self.assertFalse(can_access(user, row, "view", [rule]))

    def test_missing_or_malformed_conditions_deny(self):
        good = self.rules[1]
        user = {"role": "worker", "work_type": "plumbing", "district": "central"}
        row = {"work_type": "plumbing", "district": "central", "status": "created"}
        for conditions in (None, [], {}, [None], [{"op": "unknown"}],
                           [{"left": {"subject": "missing"}, "op": "eq", "right": {"object": "missing"}}]):
            rule = dict(good, conditions=conditions)
            self.assertFalse(can_access(user, row, "view", [rule]))
        user["attributes"] = {"role": "manager"}
        self.assertFalse(can_access(user, row, "confirmed", self.rules))


if __name__ == "__main__":
    unittest.main()
