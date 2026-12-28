from django.conf import settings


def option(name):
    """Return a StockGuard option from settings.

    Options are read at call time, and a missing name raises KeyError, so a
    value can never silently fall back to a default hidden in the logic.
    """
    return settings.STOCKGUARD[name]
