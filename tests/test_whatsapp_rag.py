import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.controllers.whatsapp import private_transcription, rag_answer
from app.schemas.whatsapp import Incoming
from app.services.whatsapp_rag import reply_language


class PrivateWhatsAppAnswerTest(unittest.TestCase):
    def test_language_uses_the_current_question_first(self):
        examples = [
            ('Do you support inventory?', 'bn', 'en'),
            ('আপনারা কী সফটওয়্যার বানান?', 'en', 'bn'),
            ('apnara inventory software banan?', 'en', 'banglish'),
            ('okay', 'banglish', 'banglish'),
        ]
        for text, saved, expected in examples:
            with self.subTest(text=text):
                self.assertEqual(reply_language(text, saved), expected)

    def test_voice_transcription_keeps_the_detected_script(self):
        request = SimpleNamespace()
        file = SimpleNamespace()
        result = {'text': 'আপনারা কী বানান?', 'language': 'bn'}
        with patch('app.controllers.whatsapp.tenant', return_value='api.zaxcode.com'), \
             patch('app.services.inference.transcribe_audio', return_value=result) as transcribe:
            self.assertEqual(private_transcription(request, file), result)
        transcribe.assert_called_once_with(file, 'auto', romanize=False)

    def test_question_bypasses_scripts_and_uses_the_shared_answer_path(self):
        payload = Incoming(business_phone_id='123', customer_id='contact:1',
                           message_id='inbound-1', text='What does inventory software cost?')
        request = SimpleNamespace(state=SimpleNamespace(ai_tenant='api.zaxcode.com'))
        reply = {'answer': 'Here is a grounded inventory answer.', 'memory_updates': {}}
        with patch('app.controllers.whatsapp.tenant', return_value='api.zaxcode.com'), \
             patch('app.controllers.whatsapp.load_facts', return_value={'business': 'jute factory'}), \
             patch('app.controllers.whatsapp.save_facts') as save, \
             patch('app.services.inference.answer_request', new_callable=AsyncMock, return_value=reply) as generate:
            self.assertEqual(asyncio.run(rag_answer(payload, request)), {'answer': reply['answer']})
        fields = generate.await_args.kwargs
        self.assertEqual(fields['text'], payload.text)
        self.assertEqual(json.loads(fields['ai_metadata']), {'business': 'jute factory'})
        self.assertEqual(fields['history'], '[]')
        self.assertTrue(fields['memory_mode'])
        self.assertFalse(fields['whatsapp_fast'])
        self.assertEqual(save.call_args.args[-2:], ('en', {}))
