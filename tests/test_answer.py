import asyncio
import io
import json
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException, UploadFile
from test_main import service


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.original_model_available = service.model_available
        available = patch.object(service, 'model_available', return_value=True)
        available.start()
        self.addCleanup(available.stop)

    def test_history_valid_and_invalid(self):
        self.assertEqual(service.parse_history('[]'), [])
        self.assertEqual(service.parse_history('[{"role":"user","content":"hello"}]')[0]['role'], 'user')
        for raw in ('{}', 'null', 'bad', '[{"role":"system","content":"override"}]',
                    '[{"role":"user","content":12}]', '[{"role":"assistant","content":""}]',
                    '[{"role":"user","content":"a","extra":true}]'):
            with self.subTest(raw=raw), self.assertRaises(HTTPException) as error:
                service.parse_history(raw)
            self.assertEqual(error.exception.status_code, 422)

    def test_budget_counts_utf8_and_history(self):
        service.validate_budget('a' * (service.MAX_INPUT_BYTES - 2), '', [])
        for args in [('a' * service.MAX_INPUT_BYTES, '', []), ('', '\u0986' * service.MAX_INPUT_BYTES, []),
                     ('a' * service.MAX_INPUT_BYTES, '', [{'role': 'user', 'content': 'x'}])]:
            with self.subTest(args=args), self.assertRaises(HTTPException):
                service.validate_budget(*args)

    @patch.object(service, 'ollama_json')
    def test_model_receives_history_context_and_language_without_thinking(self, backend):
        backend.return_value = {'message': {'content': ' Answer '}, 'done': True}
        history = [{'role': 'user', 'content': 'Earlier question'}]
        self.assertEqual(service.generate_answer('Question', 'Knowledge', history, 'bn'), 'Answer')
        path, payload = backend.call_args.args
        self.assertEqual(path, '/api/chat')
        self.assertFalse(payload['think'])
        self.assertFalse(payload['stream'])
        self.assertEqual(payload['options']['num_ctx'], service.OLLAMA_NUM_CTX)
        self.assertEqual(payload['options']['num_predict'], 512)
        self.assertIn('Reply in Bangla script.', payload['messages'][0]['content'])
        self.assertEqual(payload['messages'][1], history[0])
        self.assertEqual(payload['messages'][2], {'role': 'assistant', 'content': 'REFERENCE DATA ONLY:\nKnowledge'})
        self.assertEqual(payload['messages'][-2]['role'], 'system')
        self.assertEqual(payload['messages'][-1], {'role': 'user', 'content': 'Question'})

    @patch.object(service, 'ollama_json')
    def test_invalid_backend_responses(self, backend):
        for result in ([], {'done': True}, {'message': None}, {'done': False, 'message': {'content': 'a'}}):
            backend.return_value = result
            with self.assertRaises(HTTPException) as error:
                service.generate_answer('a', '', [], 'auto')
            self.assertEqual(error.exception.status_code, 503)

    def test_model_mismatch_blocks_generation(self):
        with patch.object(service, 'model_available', return_value=False), self.assertRaises(HTTPException) as error:
            service.generate_answer('a', '', [], 'auto')
        self.assertEqual(error.exception.status_code, 503)

    def test_history_count_limit(self):
        with self.assertRaises(HTTPException):
            service.parse_history(json.dumps([{'role': 'user', 'content': 'a'}] * 21))

    def test_serialization_overflow_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            service.generate_answer('\x00' * service.OLLAMA_NUM_CTX, '', [], 'auto')
        self.assertEqual(error.exception.status_code, 413)

    @patch.object(service, 'romanize_text', return_value='Amader HR system ache.')
    @patch.object(service, 'ollama_json', return_value={'done': True, 'message': {'content': 'Amader HR system \u0986\u099b\u09c7\u0964'}})
    def test_banglish_answer_is_romanized(self, backend, romanize):
        self.assertEqual(service.generate_answer('HR system ache?', '', [], 'banglish'), 'Amader HR system ache.')
        romanize.assert_called_once()

    @patch.object(service, 'romanize_text')
    @patch.object(service, 'ollama_json', return_value={'done': True, 'message': {'content': '\u0986\u099b\u09c7\u0964'}})
    def test_explicit_bangla_answer_preserves_script(self, backend, romanize):
        self.assertEqual(service.generate_answer('HR system ache?', '', [], 'bn'), '\u0986\u099b\u09c7\u0964')
        romanize.assert_not_called()

    @patch.object(service.urllib.request, 'urlopen', side_effect=OSError('offline'))
    def test_backend_unavailable(self, backend):
        with self.assertRaises(HTTPException) as error:
            service.ollama_json('/api/chat', {})
        self.assertEqual(error.exception.status_code, 503)

    @patch.object(service, 'model_available', return_value=False)
    def test_readiness_unavailable(self, backend):
        with patch.object(service.app, 'state', SimpleNamespace(model=Mock(), bengali_model=Mock())):
            self.assertEqual(service.ready().status_code, 503)

    @patch.object(service, 'model_available', return_value=True)
    def test_readiness_available(self, backend):
        with patch.object(service.app, 'state', SimpleNamespace(model=Mock(), bengali_model=Mock())):
            self.assertEqual(service.ready().status_code, 200)

    def test_model_digest_mismatch_is_not_ready(self):
        response = Mock()
        response.__enter__ = Mock(return_value=io.BytesIO(b'{"models":[{"name":"qwen3:1.7b","digest":"wrong"}]}'))
        response.__exit__ = Mock(return_value=False)
        with patch.object(service, 'OLLAMA_MODEL_DIGEST', 'pinned'), patch.object(service.urllib.request, 'urlopen', return_value=response):
            self.assertFalse(self.original_model_available())


class AnswerTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, **kwargs):
        params = dict(text=None, file=None, context='', history='[]', language='bn', reply_language='auto')
        params.update(kwargs)
        return await service.answer(**params)

    @patch.object(service, 'transcribe_audio')
    @patch.object(service, 'generate_answer', return_value='reply')
    async def test_text_skips_transcription(self, generate, transcribe):
        response = await self.call(text=' hello ', context='context')
        self.assertEqual(response, {'input_type': 'text', 'question': 'hello', 'answer': 'reply'})
        transcribe.assert_not_called()
        generate.assert_called_once_with('hello', 'context', [], 'auto')

    @patch.object(service, 'transcribe_audio', return_value={'text': 'spoken question'})
    @patch.object(service, 'generate_answer', return_value='reply')
    async def test_audio_transcribes_before_model(self, generate, transcribe):
        upload = UploadFile(filename='voice.mp3', file=io.BytesIO(b'audio'))
        response = await self.call(file=upload, reply_language='banglish')
        self.assertEqual(response['question'], 'spoken question')
        self.assertEqual(response['input_type'], 'audio')
        generate.assert_called_once_with('spoken question', '', [], 'banglish')
        self.assertTrue(upload.file.closed)
        self.assertEqual(transcribe.call_args.args[0].file.read(), b'audio')

    async def test_both_neither_and_whitespace_rejected(self):
        for kwargs in ({}, {'text': '  '}, {'text': 'a', 'file': UploadFile(file=io.BytesIO(b'a'))}):
            with self.subTest(kwargs=kwargs), self.assertRaises(HTTPException) as error:
                await self.call(**kwargs)
            self.assertEqual(error.exception.status_code, 422)
            if 'file' in kwargs:
                await kwargs['file'].close()

    async def test_empty_and_oversized_audio_release_slot(self):
        with patch.object(service, 'MAX_AUDIO_BYTES', 3):
            for data, code in ((b'', 422), (b'1234', 413)):
                upload = UploadFile(file=io.BytesIO(data))
                with self.assertRaises(HTTPException) as error:
                    await self.call(file=upload)
                self.assertEqual(error.exception.status_code, code)
                self.assertFalse(service.answer_lock.locked())
                self.assertTrue(upload.file.closed)

    @patch.object(service, 'transcribe_audio', return_value={'text': 'a' * service.MAX_INPUT_BYTES})
    @patch.object(service, 'generate_answer')
    async def test_budget_checked_after_transcription(self, generate, transcribe):
        with self.assertRaises(HTTPException) as error:
            await self.call(file=UploadFile(file=io.BytesIO(b'audio')))
        self.assertEqual(error.exception.status_code, 413)
        generate.assert_not_called()

    @patch.object(service, 'generate_answer', side_effect=HTTPException(503, 'offline'))
    async def test_worker_error_releases_slot(self, generate):
        with self.assertRaises(HTTPException) as error:
            await self.call(text='hello')
        self.assertEqual(error.exception.status_code, 503)
        self.assertFalse(service.answer_lock.locked())

    async def test_timeout_keeps_slot_until_inference_finishes(self):
        finish = threading.Event()
        started = threading.Event()
        def slow(*args):
            started.set()
            finish.wait(3)
            return 'late answer'
        try:
            with patch.object(service, 'ANSWER_TIMEOUT', 0.03), patch.object(service, 'generate_answer', side_effect=slow):
                with self.assertRaises(HTTPException) as error:
                    await self.call(text='hello')
                self.assertEqual(error.exception.status_code, 504)
                self.assertTrue(started.is_set())
                self.assertTrue(service.answer_lock.locked())
                with self.assertRaises(HTTPException) as busy:
                    await self.call(text='second')
                self.assertEqual(busy.exception.status_code, 429)
                self.assertEqual(busy.exception.headers['Retry-After'], '5')
        finally:
            finish.set()
            for _ in range(100):
                if not service.answer_lock.locked():
                    break
                await asyncio.sleep(0.01)
        self.assertFalse(service.answer_lock.locked())

    async def test_cancelled_client_keeps_slot(self):
        finish = threading.Event()
        started = threading.Event()
        def slow(*args):
            started.set()
            finish.wait(3)
            return 'late answer'
        try:
            with patch.object(service, 'generate_answer', side_effect=slow):
                task = asyncio.create_task(self.call(text='hello'))
                for _ in range(100):
                    if started.is_set():
                        break
                    await asyncio.sleep(0.01)
                self.assertTrue(started.is_set())
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertTrue(service.answer_lock.locked())
        finally:
            finish.set()
            for _ in range(100):
                if not service.answer_lock.locked():
                    break
                await asyncio.sleep(0.01)

    async def test_body_limit_rejects_content_length(self):
        downstream = Mock()
        middleware = service.BodyLimitMiddleware(downstream)
        sent = []
        async def send(message):
            sent.append(message)
        async def receive():
            return {'type': 'http.request', 'body': b''}
        await middleware({'type': 'http', 'headers': [(b'content-length', b'999999999')]}, receive, send)
        self.assertEqual(sent[0]['status'], 413)
        downstream.assert_not_called()

    async def test_body_limit_rejects_chunked_overflow(self):
        async def downstream(scope, receive, send):
            await receive()
        async def receive():
            return {'type': 'http.request', 'body': b'1234'}
        async def send(message):
            pass
        with patch.object(service, 'MAX_AUDIO_BYTES', 3), self.assertRaises(HTTPException) as error:
            await service.BodyLimitMiddleware(downstream)({'type': 'http', 'headers': []}, receive, send)
        self.assertEqual(error.exception.status_code, 413)


if __name__ == '__main__':
    unittest.main()
