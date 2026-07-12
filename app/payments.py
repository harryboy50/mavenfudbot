"""Payment-provider boundary and manual-wallet implementation contract."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class Settlement:
    order_id: str
    transaction_id: str
    settled: bool

class CryptoGateway(Protocol):
    """An adapter verifies provider callbacks before returning a settlement."""
    async def verify(self, payload: bytes, signature: str) -> Settlement: ...

class ManualWalletPayment:
    """Manual payment has no untrusted automatic settlement path.

    The transaction ID is persisted as pending and an authorized admin settles it
    after independently checking the blockchain/wallet.
    """
    requires_admin_verification = True
