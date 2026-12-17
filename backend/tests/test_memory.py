import unittest
from memory import rank

def artifact(i, text, semantic=0):
    return dict(id=i, problem=text,cause='',fix='',evidence='',semantic=semantic)

class RankingTests(unittest.TestCase):
    def test_semantic_without_overlap(self):
        self.assertEqual([a['id'] for a in rank('JWT authentication', [artifact(1,'Bearer prefix',.72),artifact(2,'database',.1)])],[1])
    def test_lexical_fallback(self):
        self.assertEqual([a['id'] for a in rank('Bearer prefix',[artifact(1,'Bearer prefix'),artifact(2,'database')])],[1])
    def test_unrelated(self):
        self.assertEqual(rank('JWT',[artifact(1,'database')]),[])
    def test_limit(self):
        self.assertEqual(len(rank('JWT',[artifact(i,'JWT') for i in range(10)])),5)

if __name__=='__main__': unittest.main()
