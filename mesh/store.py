"""Single event loop, single connection. Never await inside a transaction."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

TOOLS = {'coordinate': 'Discover and delegate', 'reconcile': 'Ledger calculator',
         'audit': 'Independent ledger check'}


OPTIONS = {
    'compare_reports': ('coordinate', 'Compare previous reports'),
    'refunds': ('reconcile', 'Itemize settled refunds'),
    'pending': ('audit', 'Summarize pending entries'),
}


def uid():
    return uuid4().hex


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


class Refused(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Refused(message)


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=67108864)


class Network:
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

    def remember(self, agent, category, note, run=None):
        self.db.execute('INSERT INTO memory(agent,note,category,created,run) VALUES(?,?,?,?,?)',
                        (agent, note, category, time.time(), run))

    def rows(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        require(row, 'Record unavailable')
        return dict(row)

    def login(self, name, password, register=False):
        name = name.strip().lower()
        require(2 <= len(name) <= 32 and 8 <= len(password) <= 128, 'Check username or password length')
        with self.db:
            if register:
                salt = secrets.token_bytes(16)
                try:
                    self.db.execute('INSERT INTO users VALUES(?,?,?,?)',
                                    (uid(), name, salt, password_hash(password, salt)))
                except sqlite3.IntegrityError:
                    raise Refused('Username already registered') from None
            user = self.one('SELECT * FROM users WHERE name=?', name)
            if not register:
                require(hmac.compare_digest(user['digest'], password_hash(password, user['salt'])),
                        'Invalid credentials')
            token = secrets.token_urlsafe(32)
            self.db.execute('DELETE FROM sessions WHERE expires<=?', (time.time(),))
            self.db.execute('INSERT INTO sessions VALUES(?,?,?)', (token, user['id'], time.time()+28800))
            return token, user['id']

    def create(self, owner, name, purpose, skill, scope='public'):
        name, purpose = name.strip(), purpose.strip()
        require(skill in TOOLS and 1 <= len(name) <= 32 and 1 <= len(purpose) <= 160, 'Invalid agent profile')
        key = Ed25519PrivateKey.generate()
        agent = uid()
        try:
            self.db.execute('INSERT INTO agents VALUES(?,?,?,?,?,?,?,?,?)',
                            (agent, owner, name, purpose, skill, 1, scope,
                             key.private_bytes_raw(), key.public_key().public_bytes_raw()))
        except sqlite3.IntegrityError:
            raise Refused('You already have an agent with that name') from None
        self.db.execute('INSERT INTO permissions VALUES(?,?)', (agent, skill))
        for key, (role, _) in OPTIONS.items():
            if role == skill and key != 'pending':
                self.db.execute('INSERT INTO extras VALUES(?,?)', (agent, key))
        return agent

    def profile(self, agent):
        a = self.one('SELECT id,owner,name,purpose,skill,active,scope FROM agents WHERE id=?', agent)
        a['skills'] = [r['skill'] for r in self.rows(
            'SELECT skill FROM permissions WHERE agent=? ORDER BY skill', agent)]
        a['tools'] = {s: TOOLS[s] for s in a['skills']}
        a['extras'] = [r['tool'] for r in self.rows('SELECT tool FROM extras WHERE agent=?', agent)]
        a['tool'] = TOOLS[a['skill']]
        return a

    def owned(self, owner, agent):
        a = self.profile(agent)
        require(a['owner'] == owner, 'Only the owner can control this agent')
        return a

    def enable(self, owner, agent, active):
        self.owned(owner, agent)
        self.db.execute('UPDATE agents SET active=? WHERE id=?', (active, agent))

    def sign(self, agent, recipient, action, payload, claim=None):
        body = dict(id=uid(), sender=claim or agent, recipient=recipient,
                    action=action, expires=int(time.time())+60, payload=payload)
        key = self.one('SELECT secret FROM agents WHERE id=?', agent)['secret']
        return body, Ed25519PrivateKey.from_private_bytes(key).sign(canonical(body))

    def authenticate(self, body, signature):
        sender = self.profile(body['sender'])
        receiver = self.profile(body['recipient'])
        key = self.one('SELECT public FROM agents WHERE id=?', sender['id'])['public']
        try:
            Ed25519PublicKey.from_public_bytes(key).verify(signature, canonical(body))
        except InvalidSignature:
            raise Refused('Signature does not match the claimed identity') from None
        require(body['expires'] > time.time(), 'Expired message')
        require(sender['active'] and receiver['active'], 'Agent disabled')
        require(not self.rows('SELECT id FROM messages WHERE id=?', body['id']), 'Replay blocked')
        return sender, receiver

    def deliver(self, body, signature):
        sender, receiver = self.authenticate(body, signature)
        require(body['action'] == 'ping', 'Action outside permissions')
        require(receiver['scope'] == 'public' or receiver['scope'] == sender['owner'], 'Private peer')
        self.record(body, signature)

    def record(self, body, signature):
        self.db.execute('INSERT INTO messages VALUES(?,?,?,?,?)',
                        (body['id'], body['sender'], body['recipient'], canonical(body).decode(), signature))

    def inbox(self, owner, agent):
        self.owned(owner, agent)
        return [json.loads(m['body']) for m in self.rows(
            'SELECT body FROM messages WHERE recipient=? ORDER BY rowid DESC LIMIT 30', agent)]

    def recall(self, owner, agent, before=None):
        self.owned(owner, agent)
        return self.rows("""SELECT rowid AS id,category,created,note,run FROM memory
            WHERE agent=? AND (? IS NULL OR rowid<?) ORDER BY rowid DESC LIMIT 50""",
            agent, before, before)
