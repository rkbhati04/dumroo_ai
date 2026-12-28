"""Shared validation, identifiers and canonical serialization."""
import json
from uuid import uuid4


def uid():
    return uuid4().hex


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


class Refused(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Refused(message)
