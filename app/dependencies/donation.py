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

    @classmethod
    def from_payment_method(cls, value: str) -> "DonationType":
        for method in cls:
            if method.donation_type == value:
                return method
        raise ValueError("Unsupported payment method")


# The same choices drive the form and the payment methods offered by Snap.
CHECKOUT_METHODS = {
    DonationType.BANK_TRANSFER: ("Bank transfer", "Other virtual accounts", ("permata_va", "bni_va", "bri_va", "echannel")),
    DonationType.BANK_TRANSFER_BCA_SEABANK: ("BCA / SeaBank", "Virtual account", ("bca_va", "seabank_va")),
    DonationType.BANK_TRANSFER_BSI: ("BSI", "Virtual account", ("bsi_va",)),
    DonationType.E_WALLET: ("E-wallet", "GoPay · OVO · ShopeePay", ("gopay", "ovo", "shopeepay")),
    DonationType.QRIS: ("QRIS", "Scan to pay", ("other_qris",)),
}


def checkout_method(value: str) -> DonationType:
    method = DonationType.from_payment_method(value)
    if method not in CHECKOUT_METHODS:
        raise ValueError("Unsupported payment method")
    return method
