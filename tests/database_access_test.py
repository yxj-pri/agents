from __future__ import annotations

import sqlite3
import unittest

from table_agent import DEFAULT_DB_PATH
from table_agent.db import connect


class DatabaseAccessTest(unittest.TestCase):
    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_default_database_exists_and_has_size(self) -> None:
        self.assertTrue(DEFAULT_DB_PATH.exists())
        self.assertGreater(DEFAULT_DB_PATH.stat().st_size, 1024 * 1024)

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_connection_is_read_only(self) -> None:
        with connect(DEFAULT_DB_PATH) as connection:
            row = connection.execute("SELECT name FROM sqlite_master WHERE type='table' LIMIT 1").fetchone()
            self.assertIsNotNone(row)
            with self.assertRaises(sqlite3.OperationalError):
                connection.execute("CREATE TABLE codex_write_probe(id INTEGER)")


if __name__ == "__main__":
    unittest.main()

