import asyncio
import json
import unittest
from concurrent.futures import Future
from unittest.mock import patch
from fastapi import HTTPException
from test_main import service


class MemoryTests(unittest.TestCase):
    def test_metadata_validation(self):
        facts = {'business': 'Buying house', 'location': 'Dhaka', 'language': 'bn'}
        self.assertEqual(service.parse_ai_metadata(json.dumps(facts)), facts)
        for value in ([], {'password': 'secret'}, {'location': None}, {'language': 'unknown'}):
            with self.subTest(value=value), self.assertRaises(HTTPException):
                service.parse_ai_metadata(json.dumps(value))

    def test_fact_updates_require_current_message_evidence(self):
        updates = {'location': {'value': 'Chittagong', 'evidence': 'I now live in Chittagong'},
                   'name': {'value': 'Invented', 'evidence': 'not said'},
                   'unknown': {'value': 'x', 'evidence': 'x'}, 'business': ['wrong']}
        self.assertEqual(service.validate_memory_updates(updates, 'I now live in Chittagong.'),
                         {'location': updates['location']})

    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_single_model_call_returns_reply_and_supported_updates(self, backend, available):
        backend.return_value = {'done': True, 'message': {'content': json.dumps({
            'answer': 'স্যার, আপনার তথ্য পেয়েছি।',
            'memory_updates': {'location': {'value': 'Dhaka', 'evidence': 'I live in Dhaka'}}})}}
        state = {'_memory_mode': True, 'ai_metadata': {'business': 'Buying house'}}
        result = service.generate_answer('I live in Dhaka', 'Approved knowledge', [], 'bn',
                                         instructions='', conversation_state=state)
        self.assertEqual(result['memory_updates']['location']['value'], 'Dhaka')
        backend.assert_called_once()
        payload = backend.call_args.args[1]
        self.assertIsInstance(payload['format'], dict)
        self.assertEqual([item['content'] for item in payload['messages'] if item['role'] == 'user'], ['I live in Dhaka'])
        self.assertIn('Buying house', payload['messages'][1]['content'])
        self.assertNotIn('_memory_mode', payload['messages'][1]['content'])

    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_bad_metadata_does_not_discard_a_valid_answer(self, backend, available):
        backend.return_value = {'done': True, 'message': {'content': json.dumps({
            'answer': 'Valid reply', 'memory_updates': ['invalid updates']})}}
        result = service.generate_answer('Question', '', [], 'en', conversation_state={'_memory_mode': True})
        self.assertEqual(result, {'answer': 'Valid reply', 'memory_updates': {}})

    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_broken_structured_output_is_a_controlled_failure(self, backend, available):
        backend.return_value = {'done': True, 'message': {'content': 'not JSON'}}
        with self.assertRaises(HTTPException) as error:
            service.generate_answer('Question', '', [], 'en', conversation_state={'_memory_mode': True})
        self.assertEqual(error.exception.status_code, 503)

    @patch.object(service, 'start_answer_worker')
    def test_endpoint_never_accepts_history_in_memory_mode(self, worker):
        with self.assertRaises(HTTPException) as error:
            asyncio.run(service.answer(text='Question', file=None, context='',
                history=json.dumps([{'role': 'user', 'content': 'Old message'}]),
                language='bn', reply_language='bn', backend_domain=None,
                instructions='', conversation_state='{}', memory_mode=True, ai_metadata='{}'))
        self.assertEqual(error.exception.status_code, 422)
        worker.assert_not_called()

    @patch.object(service, 'start_answer_worker')
    def test_endpoint_keeps_facts_only_in_ai_metadata(self, worker):
        future = Future(); future.set_result({'answer': 'Reply', 'memory_updates': {}})
        worker.return_value = future
        state = {'business': 'duplicate', 'lead': {'phone': '12345'}, 'state': 'ai'}
        with patch.object(service, 'answer_lock'):
            result = asyncio.run(service.answer(text='Question', file=None, context='', history='[]',
                language='bn', reply_language='bn', backend_domain=None, instructions='',
                conversation_state=json.dumps(state), business='duplicate', memory_mode=True,
                ai_metadata=json.dumps({'business': 'Buying house'})))
        sent = worker.call_args.args[-1]
        self.assertNotIn('business', sent)
        self.assertNotIn('lead', sent)
        self.assertEqual(sent['ai_metadata']['business'], 'Buying house')
        self.assertEqual(result['answer'], 'Reply')

    def test_capabilities_advertise_zero_history_memory(self):
        result = asyncio.run(service.capabilities())
        self.assertTrue(result['ai_metadata'])
        self.assertEqual(result['memory_history_messages'], 0)
        self.assertEqual(result['history_messages'], 10)


class FastReplyTests(unittest.TestCase):
    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_fast_reply_is_short_and_has_no_fact_extraction(self, backend, available):
        backend.return_value = {'done': True, 'message': {'content': 'স্যার, সাহায্য করতে পারব।'}}
        reply = service.generate_answer('How can orders be organized?', 'Approved facts', [], 'bn',
            conversation_state={'_whatsapp_fast': True, 'ai_metadata': {'business': 'Buying house'}})
        self.assertIn('স্যার', reply)
        payload = backend.call_args.args[1]
        self.assertEqual(payload['options']['num_predict'], 160)
        self.assertNotIn('format', payload)
        self.assertEqual(len(payload['messages']), 2)
        self.assertIn('Buying house', payload['messages'][1]['content'])

    @patch.object(service, 'model_available', return_value=True)
    @patch.object(service, 'ollama_json')
    def test_fast_prompt_overflow_does_not_call_model(self, backend, available):
        with self.assertRaises(HTTPException) as error:
            service.generate_answer('Question', 'x' * 7000, [], 'bn', conversation_state={'_whatsapp_fast': True})
        self.assertEqual(error.exception.status_code, 413)
        backend.assert_not_called()
