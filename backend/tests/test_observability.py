import asyncio
import json
import logging
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from observability import Registry,SafeJSONFormatter,RequestTelemetry,METRICS,TRACE,new_trace,trace_id
from model_router import complete,ProviderFailure

class MetricTests(unittest.TestCase):
    def test_histogram_is_cumulative(self):
        r=Registry()
        r.observe("provider_attempt_duration_seconds",("groq","chat"),.2)
        r.observe("provider_attempt_duration_seconds",("groq","chat"),2)
        text=r.render()
        self.assertIn('provider_attempt_duration_seconds_bucket{provider="groq",mode="chat",le="0.25"} 1',text)
        self.assertIn('provider_attempt_duration_seconds_bucket{provider="groq",mode="chat",le="+Inf"} 2',text)
        self.assertIn('provider_attempt_duration_seconds_count{provider="groq",mode="chat"} 2',text)

    def test_reject_negative_counter(self):
        r=Registry()
        with self.assertRaises(ValueError):r.add("worker_jobs_total",("success",),-1)

    def test_log_formatter_never_uses_message_or_exception_text(self):
        record=logging.LogRecord("external",logging.ERROR,"file",1,"api key SECRET %s",("private prompt",),None)
        result=SafeJSONFormatter().format(record)
        self.assertNotIn("SECRET",result);self.assertNotIn("private prompt",result)
        self.assertEqual(json.loads(result)["event"],"runtime_log")

    def test_trace_requires_server_format(self):
        self.assertEqual(new_trace("a"*32),"a"*32)
        self.assertNotEqual(new_trace("private username"),"private username")

    def test_request_id_and_route_template(self):
        observed=[];sent=[]
        async def stub(scope,receive,send):
            observed.append(trace_id())
            scope["route"]=SimpleNamespace(path="/chats/{i}")
            await send({"type":"http.response.start","status":200,"headers":[]})
            await send({"type":"http.response.body","body":b"ok"})
        async def send(message):sent.append(message)
        async def receive():return {}
        scope={"type":"http","method":"GET","path":"/chats/12345","query_string":b"secret=PRIVATE"}
        asyncio.run(RequestTelemetry(stub)(scope,receive,send))
        headers=dict(sent[0]["headers"])
        self.assertEqual(headers[b"x-request-id"].decode(),observed[0])
        self.assertIsNone(TRACE.get())
        data=METRICS.render()
        self.assertIn('route="/chats/{i}"',data)
        self.assertNotIn("/chats/12345",data);self.assertNotIn("PRIVATE",data)

    def test_unknown_path_is_not_label(self):
        async def stub(scope,receive,send):
            await send({"type":"http.response.start","status":404,"headers":[]})
        async def send(message):pass
        asyncio.run(RequestTelemetry(stub)({"type":"http","method":"POST","path":"/unique-private-path"},None,send))
        self.assertNotIn("unique-private-path",METRICS.render())
        self.assertIn('route="unmatched"',METRICS.render())

    def test_provider_attempts_include_failed_fallback(self):
        env={"AI_PROVIDER":"groq","GROQ_API_KEY":"fake","OPENAI_API_KEY":"fake"}
        def transport(profile,*args):
            if profile.provider=="groq":raise ProviderFailure(429,"private details",True)
            return "test",(1,1,2)
        with patch("model_router.observe_provider") as observe:
            result=complete([],allow_fallback=True,transport=transport,env=env)
            self.assertEqual(result.provider,"openai")
            self.assertEqual([c.args[:3] for c in observe.call_args_list],[("groq","chat","rate_limit"),("openai","chat","success")])
