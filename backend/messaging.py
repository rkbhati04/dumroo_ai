"""Signed agent conversations, verification, delivery and private inbox reads."""
import json
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from .common import Refused, canonical, require, uid


class MessagingMixin:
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
