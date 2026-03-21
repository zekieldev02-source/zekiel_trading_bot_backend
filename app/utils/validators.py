import re
from decimal import Decimal

_BASE58_ALPHABET = re.compile(r"^[1-9A-HJ-NP-Za-km-z]+$")

_SOLANA_ADDRESS_MIN_LEN = 32
_SOLANA_ADDRESS_MAX_LEN = 44


def is_valid_solana_address(address: str) -> bool:
    """Returns True if the address is syntactically valid (length 32–44, strict base58).

    Does not verify on-chain existence.
    """
    if not address:
        return False
    if not (_SOLANA_ADDRESS_MIN_LEN <= len(address) <= _SOLANA_ADDRESS_MAX_LEN):
        return False
    return bool(_BASE58_ALPHABET.match(address))


def is_positive_decimal(value: Decimal | None) -> bool:
    return value is not None and value > Decimal("0")


def is_valid_telegram_id(telegram_id: int | None) -> bool:
    """Returns True if the telegram_id is a positive non-zero integer."""
    return telegram_id is not None and telegram_id > 0
