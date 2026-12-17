import unittest,json
from conversation import event,prompt_messages,export_markdown
class ConversationTests(unittest.TestCase):
    def test_event(self): self.assertEqual(json.loads(event('delta',text='hello')[6:])['text'],'hello')
    def test_normal_question(self):
        m,a=prompt_messages([],[],'binary search'); self.assertEqual(a,[]); self.assertEqual(m[-1]['content'],'binary search')
    def test_artifact(self):
        m,a=prompt_messages([], [{'id':2,'fix':'Bearer'}], 'JWT'); self.assertIn('Bearer',m[0]['content'])
    def test_export(self): self.assertIn('## User\n\nHello',export_markdown('Chat',[{'role':'user','content':'Hello'}]))
