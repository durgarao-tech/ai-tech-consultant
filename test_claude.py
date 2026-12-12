
import os
import unittest

from dotenv import load_dotenv


class ClaudeConfigurationTests(unittest.TestCase):

    def test_api_key_configuration(self):
        load_dotenv()
        api_key = os.getenv("ANTHROPIC_API_KEY")

        if api_key:
            self.assertTrue(api_key.strip())
            print("\nClaude API key is configured.")
        else:
            print("\nClaude API key is not configured.")

    def test_model_configuration(self):
        from claude_brain import MODEL

        self.assertIsInstance(MODEL, str)
        self.assertTrue(MODEL.strip())

        print(f"\nConfigured model: {MODEL}")


if __name__ == "__main__":
    unittest.main(verbosity=2)