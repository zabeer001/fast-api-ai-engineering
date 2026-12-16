import unittest
from customer_engine import capture, approved
from enrichment_worker import merge

class CustomerEngineTests(unittest.TestCase):
    def test_buying_house_reply(self):
        text='Amr buying house er business. Amra garments and buyer der sathe deal kori. Eita automation kora dorkar.'
        facts=capture(text,{})
        self.assertEqual(facts['business'],'buying house')
        answer,kind=approved(text,facts)
        self.assertIn('বায়ারের অর্ডার',answer)
        self.assertEqual(kind,'business_development')
    def test_pharmacy_and_erp(self):
        answer,kind=approved('I need an ERP system.',{'business':'Buying house','language':'bn'})
        self.assertIn('বায়িং হাউসে',answer)
        answer,kind=approved('Amar pharmacy business. automation chai',capture('Amar pharmacy business. automation chai',{}))
        self.assertIn('ফার্মেসি',answer)
        self.assertNotIn('attendance',answer)
    def test_capture_corrections_and_retention(self):
        self.assertEqual(capture('location: Chittagong',{'business':'Buying house','location':'Dhaka'})['location'],'Chittagong')
        self.assertEqual(capture('hello',{'business':'Buying house'})['business'],'Buying house')
        facts=capture('Amar nam Tareq. Ami Dhaka te thaki.',{})
        self.assertEqual(facts['name'],'Tareq')
        self.assertEqual(facts['location'],'Dhaka')
    def test_late_extraction_cannot_replace_correction(self):
        updates={'location':{'value':'Dhaka','evidence':'I live in Dhaka'}}
        facts,sources=merge({'location':'Chittagong'},{'location':20},updates,'I live in Dhaka',10)
        self.assertEqual(facts['location'],'Chittagong')
    def test_invented_evidence_rejected(self):
        self.assertEqual(merge({}, {}, {'name':{'value':'Maria','evidence':'not said'}},'hello',1)[0],{})
    def test_pricing_contacts(self):
        answer,kind=approved('koto porbe?',{'language':'bn'})
        self.assertIn('01926645737',answer)
        self.assertIn('+880 1837 256 308',answer)
        self.assertEqual(kind,'pricing_audit')

    def test_screenshot_request_does_not_ask_business_again(self):
        text='I need a buying house software. Can you help me?'
        facts=capture(text,{})
        self.assertEqual(facts['business'],'buying house')
        answer,kind=approved(text,facts)
        self.assertIn('buyer orders',answer)
        self.assertNotIn('What does your business',answer)

    def test_jute_factory_replaces_previous_business(self):
        facts=capture('jute factory',{'business':'buying house','name':'Tareq','location':'Dhaka'})
        self.assertEqual(facts['business'],'jute factory')
        self.assertEqual(facts['name'],'Tareq')
        self.assertEqual(facts['location'],'Dhaka')
        self.assertEqual(capture('What is a jute factory?',{'business':'buying house'})['business'],'buying house')

    def test_capability_question_answers_directly_without_handover(self):
        text='Do you provide agro automation software?'
        facts=capture(text,{'business':'Buying house','language':'en'})
        answer,kind=approved(text,facts)
        self.assertIn('Yes Sir',answer)
        self.assertIn('agro',answer)
        self.assertIn('workflow automation',answer)
        self.assertNotIn('Maria',answer)
        self.assertIsNone(kind)
        self.assertEqual(facts['business'],'Buying house')

    def test_buying_house_capability_is_explicit_and_has_no_question(self):
        answer,kind=approved('Do you provide buying house software?',{'language':'en'})
        self.assertIn('Yes Sir',answer)
        self.assertIn('buying houses',answer)
        self.assertIn('workflow automation',answer)
        self.assertNotIn('?',answer)
        self.assertNotIn('Maria',answer)
        self.assertIsNone(kind)
    def test_banglish_capability_uses_bengali_without_generic_service_list(self):
        text='Apnara buying house software den?'
        answer,kind=approved(text,capture(text,{}))
        self.assertIn('বায়িং হাউস',answer)
        self.assertIn('জি স্যার',answer)
        self.assertNotIn('SaaS',answer)
        self.assertIsNone(kind)
