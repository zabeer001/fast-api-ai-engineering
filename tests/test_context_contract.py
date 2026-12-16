import json
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from test_main import service


class ContextContractTests(unittest.TestCase):
    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json', return_value={'done': True, 'message': {'content': 'Answer'}})
    def test_all_five_exchanges_reach_model_with_laravel_rules(self, backend, available):
        history = []
        for index in range(5):
            history += [{'role': 'user', 'content': f'{index}: আমার ব্যবসা নিয়ে প্রশ্ন'},
                        {'role': 'assistant', 'content': f'{index}: আপনার আগের উত্তর'}]
        state = {'lead': {'budget': '50000'}, 'language': 'bn', 'score': 'warm', 'state': 'ai', 'pending_field': 'goal'}
        service.generate_answer('সেই বাজেটের মধ্যে হবে?', 'Approved facts', history, 'bn',
                                'api.glifnode.com', 'Rules from Laravel', state)
        payload = backend.call_args.args[1]
        self.assertEqual(payload['messages'][2:12], history)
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


class CallbackContractTests(unittest.TestCase):
    def test_phone_and_callback_metadata_are_preserved(self):
        for requested in (True, False):
            state = {'lead': {'service': 'Automation', 'goal': 'Clothing shop',
                              'phone': '+8801700000000', 'audit_callback_requested': requested},
                     'pending_field': 'phone', 'language': 'bn', 'score': 'warm', 'state': 'ai'}
            self.assertEqual(service.parse_conversation_state(json.dumps(state)), state)

    def test_callback_flag_requires_boolean_and_phone_requires_bounded_string(self):
        for lead in ({'audit_callback_requested': 'true'}, {'audit_callback_requested': 1},
                     {'phone': 1700000000}, {'phone': '1' * 1001}, {'unknown': 'value'}):
            with self.subTest(lead=lead), self.assertRaises(HTTPException):
                service.parse_conversation_state(json.dumps({'lead': lead}))

    def test_legacy_conversation_state_still_works(self):
        state = {'lead': {'budget': '50000', 'features': 'Inventory'}, 'pending_field': 'goal'}
        self.assertEqual(service.parse_conversation_state(json.dumps(state)), state)

    @patch.object(service, 'start_answer_worker')
    def test_answer_endpoint_accepts_new_fields_before_inference(self, worker):
        import asyncio
        from concurrent.futures import Future
        completed = Future()
        completed.set_result({'answer': 'Reply'})
        worker.return_value = completed
        state = {'lead': {'phone': '+8801700000000', 'audit_callback_requested': True},
                 'pending_field': 'phone'}
        with patch.object(service, 'resolve_backend_domain', return_value='api.zaxcode.com'), \
             patch.object(service, 'answer_lock'):
            result = asyncio.run(service.answer(text='Business automation', file=None, context='',
                history='[]', language='bn', reply_language='bn', backend_domain='api.zaxcode.com',
                instructions='', conversation_state=json.dumps(state)))
        self.assertEqual(result, {'answer': 'Reply'})
        self.assertEqual(worker.call_args.args[-1], state)


class BusinessContextTests(unittest.TestCase):
    def test_business_is_an_explicit_validated_state_field(self):
        state = {'business': 'Buying house', 'lead': {'phone': '+8801700000000'}}
        self.assertEqual(service.parse_conversation_state(json.dumps(state)), state)
        for business in (True, [], 'x' * 1001):
            with self.subTest(business=business), self.assertRaises(HTTPException):
                service.parse_conversation_state(json.dumps({'business': business}))

    @patch.object(service, 'start_answer_worker')
    def test_business_form_field_reaches_inference_state(self, worker):
        import asyncio
        from concurrent.futures import Future
        completed = Future()
        completed.set_result({'answer': 'Reply'})
        worker.return_value = completed
        with patch.object(service, 'resolve_backend_domain', return_value='api.zaxcode.com'), \
             patch.object(service, 'answer_lock'):
            asyncio.run(service.answer(text='Can it help my orders?', file=None, context='',
                history='[]', language='bn', reply_language='bn', backend_domain='api.zaxcode.com',
                instructions='', conversation_state='{}', business='Buying house'))
        self.assertEqual(worker.call_args.args[-1]['business'], 'Buying house')
