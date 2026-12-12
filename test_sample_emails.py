
import json
import unittest
from pathlib import Path

from inbox_agent import classify_email


class SampleEmailTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        file_path = Path("data") / "sample_customer_emails.json"

        with file_path.open("r", encoding="utf-8") as file:
            cls.emails = json.load(file)

    def test_all_50_emails_are_loaded(self):
        self.assertEqual(len(self.emails), 50)

    def test_email_classification(self):
        correct = 0

        for email in self.emails:
            result = classify_email(
                email["subject"],
                email["body"]
            )

            if result["category"] == email["expected_category"]:
                correct += 1
            else:
                print(
                    f"\nMismatch: {email['email_id']} "
                    f"Expected: {email['expected_category']} "
                    f"Actual: {result['category']}"
                )

        accuracy = correct / len(self.emails) * 100

        print(f"\nClassification accuracy: {accuracy:.1f}%")
        self.assertGreaterEqual(accuracy, 80)


    def test_email_priority(self):
        correct = 0

        for email in self.emails:
            result = classify_email(
                email["subject"],
                email["body"]
            )

            if result["priority"] == email["expected_priority"]:
                correct += 1
            else:
                print(
                    f"\nPriority mismatch: {email['email_id']} "
                    f"Expected: {email['expected_priority']} "
                    f"Actual: {result['priority']}"
                )

        accuracy = correct / len(self.emails) * 100

        print(f"\nPriority accuracy: {accuracy:.1f}%")
        self.assertGreaterEqual(accuracy, 80)


if __name__ == "__main__":
    unittest.main()
