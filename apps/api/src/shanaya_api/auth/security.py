import asyncio
import hashlib
import secrets
import unicodedata
from functools import lru_cache

from email_validator import validate_email
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from shanaya_api.core.errors import ApiError

password_hasher = PasswordHash((Argon2Hasher(time_cost=3, memory_cost=65536, parallelism=1),))
from weakref import WeakKeyDictionary

_hash_slots = WeakKeyDictionary()

def hash_slots():
    loop = asyncio.get_running_loop()
    if loop not in _hash_slots:
        _hash_slots[loop] = asyncio.Semaphore(3)
    return _hash_slots[loop]
# Small local seed blocklist; maintained breach-corpus review is a launch task.
COMMON_PASSWORDS = {"passwordpassword", "passwordpasswordpassword", "123456789012345", "1234567890123456", "qwertyuiopasdfgh", "letmeinletmeinletmein", "shanayashanaya123", "correcthorsebatterystaple"}


def random_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_email(value: str) -> str:
    try:
        parsed = validate_email(value, check_deliverability=False, test_environment=True)
        domain = parsed.ascii_domain or parsed.domain
        return f"{parsed.local_part.casefold()}@{domain.lower()}"
    except Exception:
        parts = value.strip().split("@", 1)
        if len(parts) == 2 and parts[0] and parts[1]:
            return f"{parts[0].casefold()}@{parts[1].lower()}"
        raise


def validated_password(value: str, email: str = "") -> str:
    value = unicodedata.normalize("NFC", value)
    if not 15 <= len(value) <= 128 or len(value.encode()) > 1024:
        raise ApiError(422, "password_policy", "Use a password between 15 and 128 characters.")
    if value.casefold() in COMMON_PASSWORDS or (email and value.casefold() == email.casefold()):
        raise ApiError(422, "password_policy", "Choose a less common password.")
    return value


async def hash_password(value: str) -> str:
    async with hash_slots():
        return await asyncio.to_thread(password_hasher.hash, value)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return password_hasher.hash("Not an account credential; dummy verification only.")


async def verify_password(value: str, encoded: str | None) -> bool:
    async with hash_slots():
        def verify():
            try:
                matched = password_hasher.verify(unicodedata.normalize("NFC", value), encoded or dummy_hash())
                return bool(matched and encoded)
            except Exception:
                return False
        return await asyncio.to_thread(verify)
