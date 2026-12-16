"""Field encryption for private memory text using a separate local key."""
from cryptography.fernet import Fernet, InvalidToken

from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings


def _fernet(settings: Settings) -> Fernet:
    if settings.memory_encryption_key is None:
        raise ApiError(503, "memory_unavailable", "Private memory storage is unavailable.")
    return Fernet(settings.memory_encryption_key.get_secret_value().encode())


def encrypt(settings: Settings, value: str) -> str:
    return _fernet(settings).encrypt(value.encode("utf-8")).decode("ascii")


def encrypt_bytes(settings: Settings, value: bytes) -> str:
    return _fernet(settings).encrypt(value).decode("ascii")


def decrypt(settings: Settings, value: str) -> str:
    try:
        return _fernet(settings).decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        # Never echo ciphertext, key values, or crypto library details.
        raise ApiError(503, "memory_unavailable", "Saved private memory could not be read with the configured key.") from None


def decrypt_bytes(settings: Settings, value: str) -> bytes:
    try:
        return _fernet(settings).decrypt(value.encode("ascii"))
    except (InvalidToken, UnicodeEncodeError, ValueError):
        raise ApiError(503, "memory_unavailable", "Saved private memory could not be read with the configured key.") from None
