"""Anbindung an die interne KI (OpenAI-kompatibel).

  prompts.py  was an die KI geht (Abschnitt schreiben, Chat zu einem Buch)
  api_key.py  API-Schlüssel bereinigen und Probleme beschreiben
  client.py   HTTP-Aufrufe, Verbindungstest, Fehlertexte
  embed.py    Vektoren für die Schreibhilfe
"""
from .api_key import ApiKeyError
from .client import LLMAnswerError, ask, check, error_text, settings
from .embed import EmbedError, embed, embed_check, embed_model, embed_ready
from .prompts import chat_messages, code_change_messages, code_text_messages, hint_messages, place_messages, rephrase_messages, result_messages, section_messages

__all__ = ["ApiKeyError", "EmbedError", "LLMAnswerError", "ask", "chat_messages", "check", "code_change_messages", "code_text_messages", "embed", "embed_check", "embed_model", "embed_ready",
           "error_text", "hint_messages", "place_messages", "rephrase_messages", "result_messages", "section_messages", "settings"]
