from enum import Enum


class DonationType(Enum):
    CREDIT_CARD = ("credit_card", 10000)
    BANK_TRANSFER = ("bank_transfer", 1)
    BANK_TRANSFER_BCA_SEABANK = ("bank_transfer_bs", 10000)
    BANK_TRANSFER_BSI = ("bank_transfer_bsi", 1000)
    E_WALLET = ("e_wallet", 1)
    QRIS = ("qris", 1)
    INDOMARET = ("indomaret", 10000)

    def __init__(self, donation_type: str, min_amount: int):
        self.donation_type = donation_type
        self.min_amount = min_amount
