import unittest
from unittest.mock import Mock, patch

from coding_agent_harness import subagent

class TestSubagent(unittest.TestCase):

    @patch("coding_agent_harness.llm.call_llm")
    def test_normal_completion_returns_final_report(self, call_llm):
        reply = Mock(
            content = "Found the parser.",
            tool_calls = []
        )

        reply.model_dump.return_value = {
            "role": "assistant",
            "content": reply.content
        }

        call_llm.return_value = (reply, {})

        with patch("coding_agent_harness.ui.ui"):
            result = subagent.task("Where is the parser")

        call_llm.assert_called_once()

        self.assertEqual(result, reply.content)

if __name__ == "__main__":
    unittest.main()