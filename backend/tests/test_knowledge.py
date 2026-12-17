import unittest
from fastapi import HTTPException
from knowledge import source_ids, validate_supersession, conflict_pairs
from memory import retrieval_query, words

class KnowledgeTests(unittest.TestCase):
    def test_source_subset_and_deduplication(self):
        self.assertEqual(source_ids([2,2,3],[2,3]),[2,3])
    def test_sources_cannot_reference_unrelated_messages(self):
        with self.assertRaises(HTTPException):source_ids([2,99],[2,3])
    def test_model_suggestions_are_filtered(self):
        self.assertEqual(source_ids([2,99,3],[2,3],strict=False),[2,3])
    def test_sources_limit(self):
        with self.assertRaises(HTTPException):source_ids(list(range(13)),list(range(13)))
    def test_supersession_valid(self):
        validate_supersession(dict(parent_id=1,branch_id=2,supersedes_id=3),dict(id=3,parent_id=1,branch_id=2,status='merged',superseded_by=None))
    def test_supersession_cannot_cross_branch(self):
        with self.assertRaises(HTTPException):validate_supersession(dict(parent_id=1,branch_id=5,supersedes_id=3),dict(id=3,parent_id=1,branch_id=2,status='merged',superseded_by=None))
    def test_supersession_cannot_replace_twice(self):
        with self.assertRaises(HTTPException):validate_supersession(dict(parent_id=1,branch_id=2,supersedes_id=3),dict(id=3,parent_id=1,branch_id=2,status='superseded',superseded_by=4))
    def test_conflict_candidates(self):
        rows=[dict(id=1,problem='JWT auth error',fix='Add Bearer prefix'),dict(id=2,problem='JWT authentication error',fix='Repair signing secret')]
        self.assertEqual(len(conflict_pairs(rows,words)),1)
    def test_same_fix_no_conflict(self):
        rows=[dict(id=1,problem='JWT auth error',fix='Add Bearer prefix'),dict(id=2,problem='JWT authentication error',fix='Add Bearer prefix')]
        self.assertEqual(conflict_pairs(rows,words),[])
    def test_followup_uses_concrete_topic(self):
        h=[{'role':'user','content':'JWT authorization error'},{'role':'assistant','content':'Answer'},{'role':'user','content':'why'}]
        self.assertIn('JWT authorization error',retrieval_query('What was the fix?',h))
    def test_unrelated_question_not_augmented(self):
        h=[{'role':'user','content':'JWT authorization error'}]
        for q in ['Explain binary search in C++','What is binary search and how does it work?','What is a stack?']:
            self.assertEqual(retrieval_query(q,h),q)
    def test_no_prior_history(self):
        self.assertEqual(retrieval_query('why',[]),'why')
