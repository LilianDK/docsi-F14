"""Anbindung an die interne KI (OpenAI-kompatibel).

  prompts.py  was an die KI geht (Abschnitt schreiben, Chat zu einem Buch)
  api_key.py  API-Schlüssel bereinigen und Probleme beschreiben
  client.py   HTTP-Aufrufe, Verbindungstest, Fehlertexte
"""
from .api_key import ApiKeyError
from .client import LLMAnswerError, ask, check, error_text, settings
from .prompts import chat_messages, section_messages

__all__ = ["ApiKeyError", "LLMAnswerError", "ask", "chat_messages", "check", "error_text", "section_messages", "settings"]
