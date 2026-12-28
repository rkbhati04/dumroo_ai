"""Shared SQLite connection and schema. Never await inside a transaction."""
import sqlite3

from .agents.tools import OPTIONS
from .common import require
from .identity import IdentityMixin
from .memory import MemoryMixin
from .messaging import MessagingMixin


class Network(IdentityMixin, MemoryMixin, MessagingMixin):
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT UNIQUE, salt BLOB, digest BLOB);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, owner TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS agents(
            id TEXT PRIMARY KEY, owner TEXT, name TEXT, purpose TEXT, skill TEXT,
            active INTEGER, scope TEXT, secret BLOB, public BLOB, UNIQUE(owner,name));
        CREATE TABLE IF NOT EXISTS permissions(
            agent TEXT REFERENCES agents(id), skill TEXT, PRIMARY KEY(agent,skill));
        INSERT OR IGNORE INTO permissions SELECT id,skill FROM agents;
        CREATE TABLE IF NOT EXISTS messages(
            id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, body TEXT, signature BLOB);
        CREATE INDEX IF NOT EXISTS inbox ON messages(recipient);
        CREATE TABLE IF NOT EXISTS memory(agent TEXT, note TEXT);
        """)

        columns = {row['name'] for row in self.rows('PRAGMA table_info(memory)')}
        with self.db:
            if 'category' not in columns:
                self.db.execute('BEGIN')
                self.db.execute("ALTER TABLE memory ADD COLUMN category TEXT DEFAULT 'Earlier notes'")
                self.db.execute('ALTER TABLE memory ADD COLUMN created REAL')
                self.db.execute('ALTER TABLE memory ADD COLUMN run TEXT')
                self.db.execute('CREATE TABLE extras(agent TEXT REFERENCES agents(id), tool TEXT, PRIMARY KEY(agent,tool))')
                for key, (skill, _) in OPTIONS.items():
                    if key != 'pending':
                        self.db.execute('INSERT INTO extras SELECT agent,? FROM permissions WHERE skill=?',
                                        (key, skill))
            self.db.execute('CREATE INDEX IF NOT EXISTS memory_agent ON memory(agent)')

    def rows(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        require(row, 'Record unavailable')
        return dict(row)
