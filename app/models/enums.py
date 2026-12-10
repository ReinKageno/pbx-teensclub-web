from enum import Enum


class NotifyLevel(str, Enum):
    EMAIL = "email"
    SYSTEM = "system"
    DONATION = "donation"
    SAVING = "saving"

class DonationIO(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"

class DonationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class GoalStatus(str, Enum):
    ACTIVE = "active"
    UPCOMING = "upcoming"
    FINISHED = "finished"

class UserStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"