import unittest
from unittest.mock import patch
from request_history import sanitize,persist

class RequestHistoryTests(unittest.TestCase):
    def test_nested_secrets_are_redacted(self):
        value=sanitize({'text':'agro automation','Authorization':'Bearer private','nested':{'api_key':'secret','password':'private'}})
        self.assertEqual(value['text'],'agro automation')
        self.assertEqual(value['Authorization'],'[REDACTED]')
        self.assertEqual(value['nested']['api_key'],'[REDACTED]')
    def test_large_values_are_bounded(self):
        self.assertIn('[truncated]',sanitize('x'*5000))
        self.assertEqual(len(sanitize(list(range(100)))),50)
    @patch('app.middleware.request_history.session_scope',side_effect=RuntimeError('database unavailable'))
    def test_logging_failure_does_not_break_the_reply(self,connection):
        persist({})
