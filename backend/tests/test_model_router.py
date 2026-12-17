import unittest
from model_router import candidates,catalog,complete,stream,ProviderFailure,Result
from fastapi import HTTPException

ENV={"AI_PROVIDER":"groq","GROQ_API_KEY":"test","OPENAI_API_KEY":"test2",
     "CHAT_MODEL":"legacy","OPENAI_CHAT_MODEL":"alternate"}

class RoutingTests(unittest.TestCase):
    def test_default_legacy_and_explicit_selection(self):
        self.assertEqual(candidates(env=ENV)[0].model,"legacy")
        self.assertEqual(candidates("openai",env=ENV)[0].model,"alternate")
        self.assertEqual(candidates(env={**ENV,"GROQ_CHAT_MODEL":"override"})[0].model,"override")
        self.assertEqual([p.provider for p in candidates("groq",True,ENV)],["groq","openai"])

    def test_keys_and_urls_not_in_catalog(self):
        self.assertEqual(set(catalog(env=ENV)[0]),{"id","model","provider"})
        self.assertEqual(catalog(True,ENV),[{"id":"default","provider":"demo","model":"simulated"}])
        self.assertEqual(catalog(env={}),[])

    def test_unknown_or_unconfigured_profile(self):
        for profile,env in [("http://malicious.test",ENV),("openai",{"AI_PROVIDER":"groq","GROQ_API_KEY":"x"})]:
            with self.assertRaises(HTTPException):candidates(profile,True,env)

    def test_fallback_opt_in_and_actual_usage(self):
        seen=[]
        def transport(p,m,structured):
            seen.append((p.provider,structured))
            if p.provider=="groq":raise ProviderFailure(429,"rate limit",True)
            return "ok",(10,2,12)
        result=complete([],True,"default",True,transport=transport,env=ENV)
        self.assertEqual(seen,[("groq",True),("openai",True)])
        self.assertEqual((result.provider,result.model,result.attempts,result.counts),("openai","alternate",2,(10,2,12)))
        seen.clear()
        with self.assertRaises(ProviderFailure):complete([],transport=transport,env=ENV)
        self.assertEqual(seen,[("groq",False)])

    def test_no_fallback_on_access_denied(self):
        seen=[]
        def transport(p,*args):
            seen.append(p.provider)
            raise ProviderFailure(502,"access denied")
        with self.assertRaises(ProviderFailure):complete([],allow_fallback=True,transport=transport,env=ENV)
        self.assertEqual(seen,["groq"])

    def test_stream_fallback_before_first_visible_chunk(self):
        def transport(p,m):
            if p.provider=="groq":raise ProviderFailure(503,"timeout",True)
            yield "hello",None
            yield None,(2,1,3)
        first,result=list(stream([],allow_fallback=True,transport=transport,env=ENV))
        self.assertEqual(first,"hello")
        self.assertIsInstance(result,Result)
        self.assertEqual((result.provider,result.attempts,result.counts),("openai",2,(2,1,3)))

    def test_stream_failure_after_partial_text_never_switches(self):
        attempted=[]
        def transport(p,m):
            attempted.append(p.provider)
            yield "partial",None
            raise ProviderFailure(503,"timeout",True)
        gen=stream([],allow_fallback=True,transport=transport,env=ENV)
        self.assertEqual(next(gen),"partial")
        with self.assertRaises(ProviderFailure):next(gen)
        self.assertEqual(attempted,["groq"])
