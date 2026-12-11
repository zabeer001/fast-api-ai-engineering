import json
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from test_main import service


class ContextContractTests(unittest.TestCase):
    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json', return_value={'done': True, 'message': {'content': 'Answer'}})
    def test_all_ten_exchanges_reach_model_with_laravel_rules(self, backend, available):
        history = []
        for index in range(10):
            history += [{'role': 'user', 'content': f'{index}: আমার ব্যবসা নিয়ে প্রশ্ন'},
                        {'role': 'assistant', 'content': f'{index}: আপনার আগের উত্তর'}]
        state = {'lead': {'budget': '50000'}, 'language': 'bn', 'score': 'warm', 'state': 'ai', 'pending_field': 'goal'}
        service.generate_answer('সেই বাজেটের মধ্যে হবে?', 'Approved facts', history, 'bn',
                                'api.glifnode.com', 'Rules from Laravel', state)
        payload = backend.call_args.args[1]
        self.assertEqual(payload['messages'][2:22], history)
        self.assertIn('Rules from Laravel', payload['messages'][0]['content'])
        self.assertIn('50000', payload['messages'][1]['content'])
        self.assertEqual(payload['messages'][-1]['content'], 'সেই বাজেটের মধ্যে হবে?')

    def test_invalid_lead_state_is_rejected(self):
        for state in [{'lead': {'password': 'secret'}}, {'pending_field': []}, {'state': 'invalid'}]:
            with self.subTest(state=state), self.assertRaises(HTTPException):
                service.parse_conversation_state(json.dumps(state))

    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_capacity_rejection_never_sends_trimmed_prompt(self, backend, available):
        with self.assertRaises(HTTPException) as error:
            service.generate_answer('question', 'x' * service.OLLAMA_NUM_CTX, [], 'bn')
        self.assertEqual(error.exception.status_code, 413)
        backend.assert_not_called()
