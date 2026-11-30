"""Versionsnummern nach Semantic Versioning vergleichen (nur MAJOR.MINOR.PATCH)."""

import re
from dataclasses import dataclass

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


@dataclass(frozen=True, slots=True, order=True)
class Version:
    """Eine Versionsnummer wie ``0.1.0``.

    Vergleiche (``<``, ``>``) laufen Feld für Feld: erst Major, dann Minor,
    dann Patch. Dadurch ist ``0.10.0`` korrekt größer als ``0.9.0``.
    """

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> Version:
        """Liest eine Version aus Text, ein führendes ``v`` ist erlaubt.

        Args:
            text: z. B. ``"0.1.0"`` oder ``"v1.2.3"``.

        Returns:
            Die Version.

        Raises:
            ValueError: Wenn der Text nicht genau ``MAJOR.MINOR.PATCH`` ist.
                Vorabversionen wie ``0.1.0.dev0`` werden bewusst abgelehnt.
        """
        match = _VERSION.match(text.strip())
        if match is None:
            msg = f"'{text}' ist keine Version im Format MAJOR.MINOR.PATCH."
            raise ValueError(msg)
        major, minor, patch = (int(part) for part in match.groups())
        return cls(major, minor, patch)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"
