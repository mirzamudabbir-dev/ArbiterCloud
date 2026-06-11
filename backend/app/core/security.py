import hashlib
import hmac
import secrets

from cryptography.fernet import Fernet, InvalidToken

from app.config import Settings
from app.core.exceptions import AuthenticationError


def generate_api_key() -> str:
    return "cpk_" + secrets.token_hex(32)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def verify_api_key(key: str, key_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(key), key_hash)


def encrypt_credential(plaintext: str, settings: Settings) -> str:
    """Encrypt an external-provider credential for storage (§IND-7)."""
    return Fernet(settings.external_credential_key.encode()).encrypt(plaintext.encode()).decode()


def decrypt_credential(ciphertext: str, settings: Settings) -> str:
    """Decrypt a stored external-provider credential (§IND-7)."""
    try:
        return (
            Fernet(settings.external_credential_key.encode())
            .decrypt(ciphertext.encode())
            .decode()
        )
    except InvalidToken as exc:
        raise AuthenticationError("Invalid stored credential") from exc
