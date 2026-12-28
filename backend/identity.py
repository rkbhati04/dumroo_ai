"""Human sessions, agent registration and ownership enforcement."""
import hashlib
import hmac
import secrets
import sqlite3
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .agents.tools import OPTIONS, TOOLS
from .common import Refused, require, uid


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=67108864)


class IdentityMixin:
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
