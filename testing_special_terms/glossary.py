"""
Glossary service — post-processing term replacement.

Loads a YAML glossary file and applies case-insensitive
find-and-replace on translated text before it reaches the user.

Usage:
    from glossary import Glossary

    g = Glossary("pharma_glossary.yaml", target_language="de")
    corrected = g.apply("Die Neben Wirkung von Paracetamol …")
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml


class Glossary:
    """Load a YAML glossary and apply term corrections to text."""

    def __init__(self, glossary_path: str | Path, target_language: str = "de") -> None:
        self.target_language = target_language
        self._rules: list[dict[str, str]] = []
        self._compiled: list[tuple[re.Pattern, str]] = []

        self._load(glossary_path)

    # ── Public API ────────────────────────────────────────────

    def apply(self, text: str) -> str:
        """Apply all glossary rules to *text* and return the corrected version."""
        for pattern, replacement in self._compiled:
            text = pattern.sub(replacement, text)
        return text

    def get_phrase_list(self) -> list[str]:
        """Return the English phrase-list terms (for PhraseListGrammar)."""
        return self._phrase_list_en

    @property
    def rule_count(self) -> int:
        return len(self._rules)

    # ── Internals ─────────────────────────────────────────────

    def _load(self, path: str | Path) -> None:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Glossary file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data: dict[str, Any] = yaml.safe_load(f)

        # Load target-language replacement rules
        self._rules = data.get(self.target_language, [])

        # Pre-compile regex patterns (case-insensitive, word-boundary)
        for rule in self._rules:
            src = rule["source"]
            tgt = rule["target"]
            # Use word boundaries so "Tablette" doesn't match inside "Tabletten"
            # only when the source is a single word.  Multi-word sources get
            # plain case-insensitive matching.
            if " " in src:
                pattern = re.compile(re.escape(src), re.IGNORECASE)
            else:
                pattern = re.compile(rf"\b{re.escape(src)}\b", re.IGNORECASE)
            self._compiled.append((pattern, tgt))

        # Load English phrase-list terms
        self._phrase_list_en: list[str] = data.get("phrase_list_en", [])

    def __repr__(self) -> str:
        return (
            f"Glossary(lang={self.target_language!r}, "
            f"rules={len(self._rules)}, "
            f"phrases={len(self._phrase_list_en)})"
        )
