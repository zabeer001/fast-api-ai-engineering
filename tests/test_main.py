"""Run with: python -m unittest discover -s tests -v

Models and the romanizer are mocked; no model downloads or network calls.
"""
import asyncio
import importlib
import io
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException, UploadFile
from starlette.requests import Request
from starlette.responses import Response

with patch.dict(sys.modules, {'faster_whisper': SimpleNamespace(WhisperModel=Mock())}):
    service = importlib.import_module('main')


class AuthenticationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_keys = getattr(service.app.state, 'api_keys', None)
        service.app.state.api_keys = ('test-first-key', 'test-second-key')
        self.downstream = AsyncMock(return_value=Response(status_code=204))

    async def asyncTearDown(self):
        if self.original_keys is None:
            del service.app.state.api_keys
        else:
            service.app.state.api_keys = self.original_keys

    async def request(self, path, authorization=None):
        headers = [] if authorization is None else [(b'authorization', authorization.encode())]
        request = Request({'type': 'http', 'method': 'GET', 'path': path,
                           'headers': headers, 'app': service.app})
        return await service.authenticate(request, self.downstream)

    async def test_health_does_not_require_api_key(self):
        response = await self.request('/health')
        self.assertEqual(response.status_code, 204)
        self.downstream.assert_awaited_once()

    async def test_both_configured_keys_are_accepted(self):
        for key in service.app.state.api_keys:
            with self.subTest(key=key):
                response = await self.request('/transcribe', 'Bearer ' + key)
                self.assertEqual(response.status_code, 204)
        self.assertEqual(self.downstream.await_count, 2)

    async def test_bearer_scheme_is_case_insensitive(self):
        response = await self.request('/transcribe', 'bEaReR test-first-key')
        self.assertEqual(response.status_code, 204)

    async def test_invalid_or_missing_credentials_are_rejected(self):
        for value in (None, '', 'Bearer ', 'Bearer wrong', 'Basic test-first-key',
                      'Bearer test-first-key-extra', 'Bearer invalid-\u09ac'):
            with self.subTest(authorization=value):
                response = await self.request('/transcribe', value)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(json.loads(response.body), {'detail': 'Invalid API key'})
                self.assertEqual(response.headers['www-authenticate'], 'Bearer')
        self.downstream.assert_not_awaited()


class TranscriptionTests(unittest.TestCase):
    def setUp(self):
        self.general = Mock()
        self.bengali = Mock()
        self.general.transcribe.return_value = self.result('Hello', 'world', language='en')
        self.bengali.transcribe.return_value = self.result('ami bhalo achi', language='bn')
        self.state_patch = patch.object(service.app, 'state', SimpleNamespace(
            model=self.general, bengali_model=self.bengali))
        self.state_patch.start()
        self.addCleanup(self.state_patch.stop)
        self.upload = UploadFile(filename='test.wav', file=io.BytesIO(b'test-audio'))
        self.addCleanup(self.upload.file.close)

    @staticmethod
    def result(*texts, language):
        return iter(SimpleNamespace(text=text) for text in texts), SimpleNamespace(language=language)

    def test_health_response(self):
        self.assertEqual(service.health(), {'status': 'ok'})

    def test_english_combines_segments_and_closes_upload(self):
        result = service.transcribe(self.upload, language='en')
        self.assertEqual(result, {'text': 'Hello world', 'language': 'en'})
        self.assertTrue(self.upload.file.closed)
        self.bengali.transcribe.assert_not_called()

    def test_auto_language_uses_general_model_and_detection(self):
        service.transcribe(self.upload, language='auto')
        self.assertIsNone(self.general.transcribe.call_args.kwargs['language'])

    def test_bengali_uses_bengali_model(self):
        result = service.transcribe(self.upload, language='bn')
        self.assertEqual(result, {'text': 'ami bhalo achi', 'language': 'bn'})
        self.general.transcribe.assert_not_called()

    def test_unreliable_bengali_script_returns_422(self):
        self.bengali.transcribe.return_value = self.result('\u4f60\u597d', language='bn')
        with self.assertRaises(HTTPException) as raised:
            service.transcribe(self.upload, language='bn')
        self.assertEqual(raised.exception.status_code, 422)
        self.assertTrue(self.upload.file.closed)

    def test_bengali_script_is_romanized(self):
        self.bengali.transcribe.return_value = self.result('\u0986\u09ae\u09bf', language='bn')
        response = Mock()
        response.__enter__ = Mock(return_value=io.BytesIO(b'{"text": "ami"}'))
        response.__exit__ = Mock(return_value=False)
        with patch.object(service.urllib.request, 'urlopen', return_value=response) as request:
            self.assertEqual(service.transcribe(self.upload, language='bn')['text'], 'ami')
        self.assertEqual(json.loads(request.call_args.args[0].data), {'text': '\u0986\u09ae\u09bf'})

    def test_romanizer_failure_returns_503_and_closes_upload(self):
        self.bengali.transcribe.return_value = self.result('\u0986\u09ae\u09bf', language='bn')
        with patch.object(service.urllib.request, 'urlopen', side_effect=TimeoutError):
            with self.assertRaises(HTTPException) as raised:
                service.transcribe(self.upload, language='bn')
        self.assertEqual(raised.exception.status_code, 503)
        self.assertTrue(self.upload.file.closed)

    def test_invalid_audio_returns_400_and_closes_upload(self):
        self.general.transcribe.side_effect = ValueError('Invalid audio')
        with self.assertRaises(HTTPException) as raised:
            service.transcribe(self.upload, language='en')
        self.assertEqual(raised.exception.status_code, 400)
        self.assertTrue(self.upload.file.closed)


if __name__ == '__main__':
    unittest.main()


class TextOnlyLocalModeTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_startup_skips_voice_and_reports_model_readiness(self):
        import os
        with patch.object(service, 'TEXT_ONLY', True), patch.object(service.app, 'state', SimpleNamespace()), patch.dict(os.environ, {'APP_1_API_KEY':'local-first','APP_2_API_KEY':'local-second'}):
            async with service.lifespan(service.app):
                self.assertIsNone(service.app.state.model)
                self.assertIsNone(service.app.state.bengali_model)
                with patch.object(service, 'model_available', return_value=True):
                    self.assertEqual(service.ready().status_code, 200)
                with self.assertRaises(HTTPException) as error:
                    service.transcribe_audio(None, 'en')
                self.assertEqual(error.exception.status_code, 503)
