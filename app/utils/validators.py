import re
from decimal import Decimal

# Alphabet base58 utilisé par Solana
_BASE58_ALPHABET = re.compile(r"^[1-9A-HJ-NP-Za-km-z]+$")

# Les adresses Solana (clés publiques) font entre 32 et 44 caractères base58
_SOLANA_ADDRESS_MIN_LEN = 32
_SOLANA_ADDRESS_MAX_LEN = 44


def is_valid_solana_address(address: str) -> bool:
    """
    Vérifie qu'une adresse Solana est syntaxiquement valide.
    Contrôle : longueur entre 32 et 44 caractères, alphabet base58 strict.
    Ne vérifie pas l'existence on-chain.
    """
    if not address:
        return False
    if not (_SOLANA_ADDRESS_MIN_LEN <= len(address) <= _SOLANA_ADDRESS_MAX_LEN):
        return False
    return bool(_BASE58_ALPHABET.match(address))


def is_positive_decimal(value: Decimal | None) -> bool:
    """Vérifie qu'une valeur Decimal est strictement positive."""
    return value is not None and value > Decimal("0")


def is_valid_telegram_id(telegram_id: int | None) -> bool:
    """
    Vérifie qu'un telegram_id est plausible.
    Les IDs Telegram sont des entiers positifs non nuls.
    """
    return telegram_id is not None and telegram_id > 0
