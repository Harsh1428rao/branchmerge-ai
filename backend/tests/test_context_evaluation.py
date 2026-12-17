import unittest
from fastapi import HTTPException
from conversation import prompt_messages,input_size,summary_messages
from evaluation import evaluate

class BudgetTests(unittest.TestCase):
    def test_utf8_question_preserved_and_bounded(self):
        question="你好"*300
        history=[{"id":i,"role":"user" if i%2==0 else "assistant","content":"é"*1000} for i in range(12)]
        messages,artifacts,meta=prompt_messages(history,[{"id":1,"fix":"Bearer"}],question,budget=4500,diagnostics=True)
        self.assertLessEqual(input_size(messages),4500)
        self.assertEqual(messages[-1]["content"],question)
        self.assertEqual(meta["input_bytes"],input_size(messages))
        self.assertEqual(meta["full_history_messages"]+meta["excerpt_messages"]+meta["omitted_history_messages"],len(history))
        self.assertEqual(artifacts,[{"id":1,"fix":"Bearer"}])

    def test_older_history_excerpts_keep_ids(self):
        history=[{"id":1,"role":"user","content":"A"*8000},{"id":2,"role":"assistant","content":"B"*8000},{"id":3,"role":"user","content":"latest"}]
        messages,_,meta=prompt_messages(history,[],"next",budget=4000,diagnostics=True)
        self.assertIn("Older history excerpts",messages[0]["content"])
        self.assertIn('"id": 1',messages[0]["content"])
        self.assertEqual(meta["excerpt_messages"],2)

    def test_artifact_never_partially_serialized(self):
        large={"id":1,"fix":"z"*6000};small={"id":2,"fix":"Bearer"}
        _,selected,_=prompt_messages([], [large,small], "JWT",budget=3000,diagnostics=True)
        self.assertEqual(selected,[small])

    def test_question_oversize_rejected(self):
        with self.assertRaises(HTTPException) as cm:prompt_messages([],[],"😀"*3000,budget=4096)
        self.assertEqual(cm.exception.status_code,422)

    def test_summary_sources_exclude_inherited(self):
        prompt,ids=summary_messages([{"id":2,"role":"user","content":"A"*10000}],
            [{"id":1,"role":"user","content":"earlier"}],"extract JSON",budget=3000)
        self.assertEqual(ids,[2])
        self.assertLessEqual(input_size(prompt),3000)
        self.assertIn("omitted",prompt[-1]["content"])

class EvaluationTests(unittest.TestCase):
    def test_fixture_reproducible_and_unrelated(self):
        result=evaluate()
        self.assertEqual(result,evaluate())
        self.assertEqual(result["cases"],10)
        self.assertEqual(result["unrelated_false_positive_rate"],0)
        self.assertGreaterEqual(result["recall_at_5"],.8)
        self.assertEqual(result["exact_set_matches"],9)
