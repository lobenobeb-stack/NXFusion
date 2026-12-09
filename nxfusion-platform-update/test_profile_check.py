import unittest
from profile_check import inspect_log

class ProfileTests(unittest.TestCase):
    def test_provisional(self):
        report = inspect_log(['[RED] provisional game profile: values guessed from survey'])
        self.assertEqual(report['profile_status'], 'provisional_warning_detected')
        self.assertFalse(report['gameplay_verified'])
    def test_missing_warning_is_not_success(self):
        self.assertEqual(inspect_log(['IPA created'])['profile_status'], 'unknown')
    def test_redaction(self):
        report = inspect_log(['provisional profile at C:/private/path'])
        self.assertNotIn('private/path', str(report))

if __name__ == '__main__': unittest.main()
