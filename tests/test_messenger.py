import hashlib
import hmac

from app.messenger import verify_signature


def test_verify_signature_skipped_when_no_secret():
    assert verify_signature("", None, b"body") is True
    assert verify_signature("", "sha256=whatever", b"body") is True


def test_verify_signature_happy_path():
    secret = "topsecret"
    body = b'{"hello": "world"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_signature(secret, sig, body) is True


def test_verify_signature_bad_sig():
    assert verify_signature("topsecret", "sha256=deadbeef", b"body") is False
    assert verify_signature("topsecret", None, b"body") is False
    assert verify_signature("topsecret", "bad-format", b"body") is False
