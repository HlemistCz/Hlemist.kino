"""Offline release lifetime; enforcement disabled until updates are verified."""
from datetime import date, timedelta
RELEASE_DATE = date(2026, 12, 26)
VALID_DAYS = 180
EXPIRY_DATE = RELEASE_DATE + timedelta(days=VALID_DAYS)
ENFORCE_EXPIRY = False

def remaining_days(today=None):
    today = today if today is not None else date.today()
    return max(0, min(VALID_DAYS, (EXPIRY_DATE - today).days))

def status(today=None):
    days = remaining_days(today)
    return 'expired' if days == 0 else 'urgent' if days <= 7 else 'warning' if days <= 30 else 'valid'
