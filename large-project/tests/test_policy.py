from dataclasses import FrozenInstanceError
import json
import unittest

from treeledger.errors import PolicyError
from treeledger.policy import ScanPolicy


class PolicyTests(unittest.TestCase):
    def test_defaults_are_empty_and_immutable(self):
        policy = ScanPolicy()
        for is_dir in (False, True):
            self.assertFalse(policy.excludes("work/.hidden", is_dir=is_dir))
        with self.assertRaises(FrozenInstanceError):
            policy.exclude = ("*",)

    def test_match_basename_including_hidden_files_at_any_depth(self):
        policy = ScanPolicy(("*.log", "图-?[0-9].jpg"))
        for path in ("a.log", "a/b/.error.log", "图-甲4.jpg", "sub/图-b3.jpg"):
            with self.subTest(path=path):
                self.assertTrue(policy.excludes(path, is_dir=False))
                self.assertFalse(policy.excludes(path, is_dir=True))
        for path in ("a.LOG", "图-bA.jpg", "dir.log/item", "图-b34.jpg"):
            self.assertFalse(policy.excludes(path, is_dir=False))

    def test_separators_anchor_and_single_star_cannot_cross_components(self):
        policy = ScanPolicy(("data/*/temp[!x]",))
        self.assertTrue(policy.excludes("data/b/tempy", is_dir=False))
        for path in ("sub/data/b/tempy", "data/tempy", "data/b/c/tempy", "data/b/tempx"):
            self.assertFalse(policy.excludes(path, is_dir=False))

    def test_recursive_globs_match_zero_or_many_components(self):
        policy = ScanPolicy(("**/reports/**/part-?.csv", "assets/**/cache/**", "**/*.bak"))
        for path in (
            "reports/part-1.csv", "a/b/reports/c/d/part-a.csv", "assets/cache/file",
            "assets/a/cache/b/c", "root.bak", "sub/item.bak",
        ):
            with self.subTest(path=path):
                self.assertTrue(policy.excludes(path, is_dir=False))
        for path in ("report/part-a.csv", "reports/part-ab.csv", "a/assets/cache/file"):
            self.assertFalse(policy.excludes(path, is_dir=False))

    def test_directory_and_file_rule_names_do_not_conflict(self):
        policy = ScanPolicy(("shared",), ("shared/", "src/**/build-?"))
        self.assertTrue(policy.excludes("src/build-a", is_dir=True))
        self.assertFalse(policy.excludes("src/build-a", is_dir=False))
        for is_dir in (False, True):
            self.assertTrue(policy.excludes("a/shared", is_dir=is_dir))

    def test_reject_invalid_and_ambiguous_rules_in_both_fields(self):
        for rule in (
            "", " ", "/absolute", "/", "a//x", "a/./x", "./x", "..", "dir/../x",
            "../outside", "a/..", "C:/drive", r"C:\drive", r"..\x", "a\0b",
            "x\ny", "!keep", "a//", "\udcff", 1, None,
        ):
            for field in ("exclude", "exclude_dirs"):
                with self.subTest(rule=rule, field=field), self.assertRaises(PolicyError):
                    ScanPolicy(**{field: (rule,)})
        with self.assertRaises(PolicyError):
            ScanPolicy(("dir/",))
        with self.assertRaises(PolicyError):
            ScanPolicy("*.tmp")

    def test_canonical_policy_round_trip(self):
        a = ScanPolicy(("*.tmp", "*.bak", "*.tmp"), ("out", "out/", "归档/"))
        b = ScanPolicy(("*.bak", "*.tmp"), ("归档", "out"))
        self.assertEqual(a, b)
        self.assertEqual(a.to_json(), b.to_json())
        self.assertEqual(ScanPolicy.from_json(a.to_json()), b)
        self.assertEqual(json.loads(a.to_json()), {
            "version": 1, "exclude": ["*.bak", "*.tmp"], "exclude_dirs": ["out", "归档"],
        })

    def test_reject_invalid_saved_policies_instead_of_falling_back(self):
        valid = json.loads(ScanPolicy().to_json())
        invalid = [
            None, b"{}", "broken", "null", "[]", "{}", '{"version":1,"version":1,'
            '"exclude":[],"exclude_dirs":[]}',
        ]
        for change in (
            {"version": True}, {"version": 2}, {"extra": 1}, {"exclude": "*"},
            {"exclude": ["../x"]}, {"exclude_dirs": [42]}, {"exclude_dirs": None},
        ):
            invalid.append(json.dumps(valid | change))
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(PolicyError):
                ScanPolicy.from_json(value)
