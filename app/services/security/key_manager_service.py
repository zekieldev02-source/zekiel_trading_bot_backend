import base64
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from solders.keypair import Keypair

from app.core.config import settings

_logger = __import__("logging").getLogger(__name__)

_NONCE_SIZE = 12


class KeyDecryptionError(Exception):
    pass


class KeyManagerService:

    @staticmethod
    def generate_wallet() -> tuple[str, str]:
        """Generate a new Solana keypair.

        Returns (public_key, encrypted_private_key).
        The raw private key is never stored or logged.
        """
        keypair = Keypair()
        public_key = str(keypair.pubkey())
        encrypted = KeyManagerService._encrypt(bytes(keypair))
        return public_key, encrypted

    @staticmethod
    def import_wallet(raw_private_key: str) -> tuple[str, str]:
        """Import an existing Solana wallet from a raw private key string.

        Accepts:
        - Base58 string (Phantom export — "Settings → Export Private Key")
        - JSON int array "[1,2,...,64]" (full 64-byte keypair)
        - JSON int array "[1,2,...,32]" (seed only — 32 bytes)

        Returns (public_key, encrypted_private_key).
        Raises ValueError if the format is invalid.
        """
        raw = raw_private_key.strip()
        try:
            if raw.startswith("["):
                byte_list = json.loads(raw)
                if not isinstance(byte_list, list) or not all(isinstance(b, int) for b in byte_list):
                    raise ValueError("Expected a JSON array of integers.")
                key_bytes = bytes(byte_list)
                if len(key_bytes) == 64:
                    keypair = Keypair.from_bytes(key_bytes)
                elif len(key_bytes) == 32:
                    keypair = Keypair.from_seed(key_bytes)
                else:
                    raise ValueError(f"Invalid key length: {len(key_bytes)} bytes. Expected 32 or 64.")
            else:
                # Base58 string — Phantom "Export Private Key" default format
                keypair = Keypair.from_base58_string(raw)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Could not parse private key: {exc}") from exc

        public_key = str(keypair.pubkey())
        encrypted = KeyManagerService._encrypt(bytes(keypair))
        return public_key, encrypted

    @staticmethod
    def get_keypair(encrypted_private_key: str) -> Keypair:
        """Decrypt and return the Solana Keypair.

        Only call this from execution_engine at the moment of signing.
        """
        raw = KeyManagerService._decrypt(encrypted_private_key)
        return Keypair.from_bytes(raw)

    @staticmethod
    def _encrypt(private_key_bytes: bytes) -> str:
        """AES-256-GCM encryption.

        Stored format: base64(nonce[12] + ciphertext_with_tag).
        """
        key = _get_master_key()
        nonce = os.urandom(_NONCE_SIZE)
        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, private_key_bytes, None)
        return base64.b64encode(nonce + ciphertext).decode()

    @staticmethod
    def _decrypt(encrypted: str) -> bytes:
        """AES-256-GCM decryption.

        Raises KeyDecryptionError if the key or ciphertext is invalid.
        """
        try:
            key = _get_master_key()
            raw = base64.b64decode(encrypted)
            nonce, ciphertext = raw[:_NONCE_SIZE], raw[_NONCE_SIZE:]
            aesgcm = AESGCM(key)
            return aesgcm.decrypt(nonce, ciphertext, None)
        except Exception as exc:
            raise KeyDecryptionError("Failed to decrypt private key.") from exc


def _get_master_key() -> bytes:
    raw = settings.ENCRYPTION_MASTER_KEY
    if not raw:
        raise KeyDecryptionError("ENCRYPTION_MASTER_KEY is not set.")
    return base64.b64decode(raw)
