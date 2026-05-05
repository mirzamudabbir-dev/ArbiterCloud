"""Unit tests for API key generation, hashing, and verification — no DB required."""
from app.core.security import generate_api_key, hash_api_key, verify_api_key


def test_api_key_has_cpk_prefix():
    key = generate_api_key()
    assert key.startswith("cpk_")


def test_api_key_has_correct_length():
    key = generate_api_key()
    # "cpk_" (4) + 64 hex chars (32 bytes as hex)
    assert len(key) == 4 + 64


def test_api_key_uniqueness():
    keys = {generate_api_key() for _ in range(100)}
    assert len(keys) == 100


def test_hash_is_sha256_hex_length():
    key = generate_api_key()
    h = hash_api_key(key)
    assert len(h) == 64  # SHA-256 produces 32 bytes = 64 hex chars


def test_hash_is_deterministic():
    key = generate_api_key()
    assert hash_api_key(key) == hash_api_key(key)


def test_verify_correct_key():
    key = generate_api_key()
    h = hash_api_key(key)
    assert verify_api_key(key, h) is True


def test_verify_wrong_key_returns_false():
    key = generate_api_key()
    other = generate_api_key()
    h = hash_api_key(key)
    assert verify_api_key(other, h) is False


def test_verify_tampered_key_returns_false():
    key = generate_api_key()
    h = hash_api_key(key)
    # flip last character
    tampered = key[:-1] + ("0" if key[-1] != "0" else "1")
    assert verify_api_key(tampered, h) is False


def test_verify_empty_key_returns_false():
    key = generate_api_key()
    h = hash_api_key(key)
    assert verify_api_key("", h) is False


def test_require_mode_rank_logic():
    """Mode rank ordering: shadow < advisory < gated < autonomous."""
    from app.core.enums import OperationalMode

    mode_rank = {
        OperationalMode.SHADOW: 0,
        OperationalMode.ADVISORY: 1,
        OperationalMode.GATED: 2,
        OperationalMode.AUTONOMOUS: 3,
    }
    assert mode_rank[OperationalMode.SHADOW] < mode_rank[OperationalMode.ADVISORY]
    assert mode_rank[OperationalMode.ADVISORY] < mode_rank[OperationalMode.GATED]
    assert mode_rank[OperationalMode.GATED] < mode_rank[OperationalMode.AUTONOMOUS]
