import unittest
from unittest.mock import Mock, patch

import httpx
from openai import RateLimitError

from coding_agent_harness import llm


class LLMTests(unittest.TestCase):

    @patch("coding_agent_harness.llm.time.sleep")
    @patch.object(llm.client.chat.completions, "create")
    def test_rate_limit_recovery(self, create, sleep):

        response = httpx.Response(
            429,
            request=httpx.Request(
                "POST",
                "https://example.com"
            )
        )

        error = RateLimitError(
            "Too many requests",
            response=response,
            body=None,
        )

        success = Mock()
        success.choices = [
            Mock(message=Mock(content="Success"))
        ]
        success.usage.prompt_tokens = 100
        success.usage.completion_tokens = 20

        create.side_effect = [
            error,
            error,
            success,
        ]

        message, usage = llm.call_llm([
            {"role": "user", "content": "Hello"}
        ])

        self.assertEqual(create.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(message.content, "Success")


if __name__ == "__main__":
    unittest.main()