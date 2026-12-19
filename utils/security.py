"""Sécurité : hachage des codes PIN (PBKDF2-HMAC-SHA256 + sel aléatoire)."""

import hashlib
import hmac
import os
import re

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000
SALT_BYTES = 16
PIN_PATTERN = re.compile(r"^\d{4,6}$")


def hash_pin(pin, iterations=ITERATIONS):
    if not PIN_PATTERN.match(str(pin)):
        raise ValueError("Le code PIN doit contenir 4 à 6 chiffres.")
    salt = os.urandom(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt, iterations)
    return f"{ALGORITHM}${iterations}${salt.hex()}${digest.hex()}"


def verify_pin(pin, stored):
    if not stored or not isinstance(stored, str):
        return False
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", str(pin).encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def is_valid_pin_format(pin):
    return bool(PIN_PATTERN.match(str(pin)))
