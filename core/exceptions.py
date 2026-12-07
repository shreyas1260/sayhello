"""Domain exceptions for Say Hello."""


class HeyStrangerError(Exception):
    """Base domain exception."""


class UnauthorizedAdminError(HeyStrangerError):
    """Raised when a non-admin attempts an administrative action."""


class MaintenanceModeError(HeyStrangerError):
    """Raised when maintenance mode blocks new matches."""
