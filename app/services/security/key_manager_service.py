import base64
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
