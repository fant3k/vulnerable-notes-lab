"""Defensive checks for the reference data layer. No network or running server."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from vuln_notes import database


class IsolatedDatabase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "notes.sqlite3"


class ConnectionTests(IsolatedDatabase):
    def test_initialization_releases_the_connection(self):
        # Keep a reference so this test does not depend on garbage collection.
        db = database.get_connection(self.db)
        self.addCleanup(db.close)
        with patch.object(database, "get_connection", return_value=db):
            database.init_database(self.db)
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")

    def test_success_commits_and_closes(self):
        database.init_database(self.db)
        with database.database_session(self.db) as db:
            db.execute("UPDATE notes SET title = 'Updated'")
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")
        with closing(database.get_connection(self.db)) as check:
            self.assertEqual(
                check.execute("SELECT title FROM notes LIMIT 1").fetchone()[0], "Updated"
            )

    def test_error_rolls_back_and_closes(self):
        database.init_database(self.db)
        with self.assertRaisesRegex(ValueError, "cancel"):
            with database.database_session(self.db) as db:
                db.execute("UPDATE notes SET title = 'Discarded'")
                raise ValueError("cancel")
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")
        with closing(database.get_connection(self.db)) as check:
            self.assertEqual(
                check.execute("SELECT COUNT(*) FROM notes WHERE title = 'Discarded'").fetchone()[0],
                0,
            )


class OwnershipTests(IsolatedDatabase):
    def setUp(self):
        super().setUp()
        database.init_database(self.db)
        self.conn = database.get_connection(self.db)
        self.addCleanup(self.conn.close)
        self.users = [r[0] for r in self.conn.execute("SELECT id FROM users ORDER BY id")]
        # Include a fourth user who owns no notes, in addition to the seeded roles.
        extra = self.conn.execute(
            "INSERT INTO users (username, password) VALUES ('reader', 'demo')"
        )
        self.users.append(extra.lastrowid)

    def test_list_and_detail_both_match_independent_ownership_records(self):
        # A list/detail equality check alone could conceal a bug shared by both queries.
        ownership = dict(self.conn.execute("SELECT id, owner_id FROM notes"))
        self.assertTrue(ownership)
        for viewer in self.users:
            expected = {key for key, owner in ownership.items() if owner == viewer}
            rows = database.list_notes_for_user(self.conn, viewer)
            self.assertCountEqual([row["id"] for row in rows], expected)
            for key, owner in ownership.items():
                with self.subTest(viewer=viewer, note=key):
                    row = database.get_note_for_owner(
                        self.conn, str(key), authenticated_user_id=viewer
                    )
                    if owner == viewer:
                        self.assertIsNotNone(row)
                        self.assertEqual(row["id"], key)
                    else:
                        self.assertIsNone(row)

    def test_new_note_stays_private_and_missing_note_looks_the_same_as_a_denial(self):
        owner = self.users[-1]
        key = database.create_note(self.conn, owner, "Test note", "Only the owner sees this")
        for viewer in self.users:
            with self.subTest(viewer=viewer):
                row = database.get_note_for_owner(self.conn, str(key), authenticated_user_id=viewer)
                missing = database.get_note_for_owner(
                    self.conn, str(key + 1), authenticated_user_id=viewer
                )
                self.assertIsNone(missing)
                if viewer == owner:
                    self.assertIsNotNone(row)
                    self.assertEqual(row["body"], "Only the owner sees this")
                else:
                    self.assertIsNone(row)
