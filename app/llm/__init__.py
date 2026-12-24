"""Anbindung an die interne KI (OpenAI-kompatibel).

  prompts.py  was an die KI geht (Aufgabe je Zielgruppe, Projektübersicht)
  api_key.py  API-Schlüssel bereinigen und Probleme beschreiben
  client.py   HTTP-Aufrufe, Verbindungstest, Fehlertexte
"""
from .api_key import ApiKeyError
from .client import LLMAnswerError, check, error_text, write_page
from .prompts import build_messages

__all__ = ["ApiKeyError", "LLMAnswerError", "build_messages", "check", "error_text", "write_page"]
