"""Absätze eines Texts, so wie Schreibhilfe und Vektoren sie vergleichen."""
import hashlib
import re

import links
import marks
import tables

MIN_CHARS = 40   # kürzere Absätze ähneln sich zu oft zufällig
_CODE = re.compile(r"\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"#{1,6} ")


def readable(paragraph: str) -> str:
    """Absatz ohne Auszeichnung: nur, was man liest."""
    text = links.LINK.sub(lambda m: m[1], marks.bare(paragraph))
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", text, flags=re.M)
    return re.sub(r"\s+", " ", re.sub(r"`{3,}|^#{1,6} ", "", text)).strip()


def prose(text: str) -> list[str]:
    """Absätze ohne Code, Zwischenüberschriften und Platzhalter für Tabellen."""
    return [p for p in tables.words({"text": text}) if not _CODE.match(p) and not _HEADING.match(p)]


def comparable(text: str) -> list[tuple[str, str]]:
    """(Absatz, lesbarer Text) für alle Absätze, die lang genug zum Vergleichen sind."""
    return [(p, r) for p in prose(text) if len(r := readable(p)) >= MIN_CHARS]


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:32]
