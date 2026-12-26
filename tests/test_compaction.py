import unittest
from unittest.mock import patch

from coding_agent_harness import config
from coding_agent_harness.compact import needed

@patch.object(config, "CONTEXT_WINDOW", 40000)
@patch.object(config, "COMPACT_AT", 0.85)

class CompactionTests(unittest.TestCase):

    def test_below_threshold(self):
        usage = {"prompt_tokens": 33999}

        self.assertFalse(needed(usage))

    def test_exact_threshold(self):
        usage = {"prompt_tokens": 34000}

        self.assertFalse(needed(usage))

    def test_above_threshold(self):
        usage = {"prompt_tokens": 34001}

        self.assertTrue(needed(usage))

    def test_empty_context(self):
        usage = {"prompt_tokens": 0}

        self.assertFalse(needed(usage))

if __name__ == "__main__":
    unittest.main()