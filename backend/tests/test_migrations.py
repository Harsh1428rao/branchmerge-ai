import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from migrate import discover,apply,ready

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        (self.folder/"0001_base.sql").write_text("CREATE TABLE test(id int);")
        (self.folder/"0002_extend.sql").write_text("ALTER TABLE test ADD COLUMN value text;")

    def test_discovery_order_and_checksum(self):
        rows=discover(self.folder)
        self.assertEqual([r[0] for r in rows],[1,2])
        self.assertEqual(rows[0][2],hashlib.sha256(rows[0][3].encode()).hexdigest())

    def test_reject_gap_or_duplicate(self):
        (self.folder/"0002_extend.sql").rename(self.folder/"0003_extend.sql")
        with self.assertRaises(RuntimeError):discover(self.folder)

    def test_new_install_locks_then_applies_each_migration(self):
        c=Mock();c.execute.return_value.fetchall.return_value=[]
        self.assertEqual(apply(c,self.folder),2)
        calls=[x.args[0] for x in c.execute.call_args_list]
        self.assertIn("pg_advisory_xact_lock",calls[0])
        self.assertEqual(sum("INSERT INTO schema_migrations" in x for x in calls),2)
        self.assertNotIn("COMMIT",calls)

    def test_only_unapplied_migrations(self):
        first=discover(self.folder)[0]
        c=Mock();c.execute.return_value.fetchall.return_value=[dict(zip(("version","name","checksum"),first[:3]))]
        apply(c,self.folder)
        calls=[x.args[0] for x in c.execute.call_args_list]
        self.assertNotIn(first[3],calls)
        self.assertIn(discover(self.folder)[1][3],calls)

    def test_reject_checksum_drift_or_newer_database(self):
        for row in ({"version":1,"name":"0001_base.sql","checksum":"different"},{"version":3,"name":"future","checksum":"x"}):
            c=Mock();c.execute.return_value.fetchall.return_value=[row]
            with self.assertRaises(RuntimeError):apply(c,self.folder)
            self.assertFalse(any("INSERT INTO schema_migrations" in x.args[0] for x in c.execute.call_args_list))

    def test_already_migrated_does_not_execute_ddl(self):
        c=Mock()
        c.execute.return_value.fetchall.return_value=[dict(zip(("version","name","checksum"),r[:3])) for r in discover(self.folder)]
        apply(c,self.folder)
        self.assertEqual(c.execute.call_count,3)
