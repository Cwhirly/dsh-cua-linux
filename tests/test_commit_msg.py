import unittest

from tools.check_commit_msg import MAX_SUBJECT_LENGTH, message_errors, subject_of


class CommitMessageTests(unittest.TestCase):
    def test_subject_skips_comments(self):
        self.assertEqual(
            subject_of("# comment\n\nfix(x11): parse class names\nbody"),
            "fix(x11): parse class names",
        )

    def test_valid_messages(self):
        for message in (
            "feat: add floating window support",
            "fix(x11): parse WM_CLASS correctly",
            "chore!: drop Python 3.11",
            "docs(readme): explain Nix setup",
        ):
            self.assertEqual(message_errors(message), [])

    def test_merge_commits_are_ignored(self):
        self.assertEqual(message_errors("Merge branch 'main' into feature"), [])

    def test_unknown_type_is_rejected(self):
        self.assertTrue(message_errors("update everything"))
        self.assertTrue(message_errors("feature: add a thing"))

    def test_missing_space_is_rejected(self):
        self.assertTrue(message_errors("fix:missing space"))

    def test_subject_length(self):
        prefix = "feat: "
        self.assertEqual(message_errors(prefix + "a" * (MAX_SUBJECT_LENGTH - len(prefix))), [])
        self.assertTrue(message_errors(prefix + "a" * (MAX_SUBJECT_LENGTH - len(prefix) + 1)))

    def test_subject_has_no_trailing_period(self):
        self.assertTrue(message_errors("fix: correct thing."))

    def test_empty_message(self):
        self.assertEqual(message_errors("# only comments\n"), ["commit message is empty"])


if __name__ == "__main__":
    unittest.main()
