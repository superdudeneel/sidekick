import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coding_agent_harness.tools import str_replace


class FileEditTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.root = Path(temp.name)

        env = patch.dict(
            os.environ,
            {"SIDEKICK_WORKSPACE": str(self.root)}
        )
        env.start()
        self.addCleanup(env.stop)

        self.file = self.root / "example.txt"

    def test_unique_replacement(self):
        self.file.write_text("hello world")

        str_replace("example.txt", "world", "Neel")

        self.assertEqual(self.file.read_text(), "hello Neel")

    def test_duplicate_match_rejected(self):
        self.file.write_text("hello hello")

        result = str_replace("example.txt", "hello", "hi")

        self.assertIn("Error", result)
        self.assertEqual(self.file.read_text(), "hello hello")

    def test_multi_edit(self):
        self.file.write_text("hello hello")

        str_replace(
            "example.txt",
            "hello",
            "hi",
            allow_multi_edit=True
        )

        self.assertEqual(self.file.read_text(), "hi hi")

    def test_missing_match(self):
        self.file.write_text("hello")

        result = str_replace("example.txt", "xyz", "hi")

        self.assertIn("Error", result)
        self.assertEqual(self.file.read_text(), "hello")

if __name__ == "__main__":
    unittest.main()