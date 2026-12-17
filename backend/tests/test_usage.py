import unittest
from decimal import Decimal
from types import SimpleNamespace
from usage import extract_usage, estimate

class UsageTests(unittest.TestCase):
    def test_standard_counts(self):
        self.assertEqual(extract_usage(SimpleNamespace(usage=SimpleNamespace(prompt_tokens=100,completion_tokens=20,total_tokens=120))),(100,20,120))
    def test_provider_metadata(self):
        self.assertEqual(extract_usage({'x_groq':{'usage':{'prompt_tokens':10,'completion_tokens':5}}}),(10,5,15))
    def test_missing_counts(self):
        self.assertIsNone(extract_usage({}))
        self.assertEqual(extract_usage({'usage':{'prompt_tokens':0}}),(0,None,None))
    def test_configured_price(self):
        env=dict(PRICE_PROVIDER='groq',PRICE_MODEL='test',PRICE_INPUT_USD_PER_1M='1',PRICE_OUTPUT_USD_PER_1M='2')
        self.assertEqual(estimate('groq','test',(1000,2000,3000),env),Decimal('.005'))
        self.assertIsNone(estimate('groq','other',(1000,2000,3000),env))
        self.assertIsNone(estimate('groq','test',(None,2000,None),env))
    def test_invalid_rates(self):
        for rate in ('NaN','Infinity','-1','abc'):
            env=dict(PRICE_PROVIDER='groq',PRICE_MODEL='test',PRICE_INPUT_USD_PER_1M=rate,PRICE_OUTPUT_USD_PER_1M='2')
            self.assertIsNone(estimate('groq','test',(1,2,3),env))

    def test_multiple_model_prices(self):
        env={"MODEL_PRICES_JSON":'{"groq:test":[1,2],"openai:other":[3,4]}'}
        self.assertEqual(estimate("groq","test",(1000000,1000000,2000000),env),Decimal("3"))
        self.assertEqual(estimate("openai","other",(1000000,1000000,2000000),env),Decimal("7"))
        self.assertIsNone(estimate("openai","unpriced",(1,2,3),env))
        self.assertIsNone(estimate("groq","test",(1,2,3),{"MODEL_PRICES_JSON":"invalid"}))
