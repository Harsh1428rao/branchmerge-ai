"""Structural regression guard; runtime isolation is covered by auth_smoke.py."""
import ast
from pathlib import Path
import unittest
from usage import report

class ScopeTests(unittest.TestCase):
    def test_all_private_main_routes_have_workspace_dependency(self):
        tree=ast.parse(Path(__file__).resolve().parents[1].joinpath('main.py').read_text())
        paths=[]
        for fn in tree.body:
            if not isinstance(fn,ast.FunctionDef):continue
            for dec in fn.decorator_list:
                if not isinstance(dec,ast.Call) or not isinstance(dec.func,ast.Attribute):continue
                if dec.func.attr not in ('get','post','put','patch','delete'):continue
                path=dec.args[0].value
                if path in ('/health','/ready'):continue
                paths.append(path)
                defaults=dict(zip([a.arg for a in fn.args.args][-len(fn.args.defaults):],fn.args.defaults))
                expected='workspace'
                if fn.name in {'create','fork','send','summarize','edit','replacement','rename','stream_send','regenerate','submit_job','cancel_job'}:expected='write_workspace'
                elif fn.name in {'action','revalidate'}:expected='review_workspace'
                elif fn.name in {'delete_tree','delete_chat','archive_chat','restore_chat'}:expected='manage_workspace'
                self.assertEqual(ast.unparse(defaults['scope']),f'Depends({expected})',path)
                if dec.func.attr!='get':
                    self.assertNotEqual(expected,'workspace',path)
                    self.assertEqual(ast.unparse(defaults['user']),'Depends(principal)',path)
                    source=ast.unparse(fn)
                    self.assertTrue(any(call in source for call in ('guard(c, scope','lock_artifact(c, i, scope','admit_direct(i, scope')),path)
        self.assertGreaterEqual(len(paths),20)
    def test_usage_query_is_workspace_scoped(self):
        class FakeDB:
            def execute(self,query,params):
                self.query=query;self.params=params;return self
            def fetchall(self):return []
        db=FakeDB()
        report(db,workspace_id=42)
        self.assertIn('ch.workspace_id=%s',db.query)
        self.assertEqual(db.params,(42,None,None))
        report(db,9,workspace_id=42)
        self.assertEqual(db.params,(42,9,9))
