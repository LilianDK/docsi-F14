"""Anbindung an die interne KI (OpenAI-kompatibel).

  prompts.py  was an die KI geht (Abschnitt schreiben, Chat zu einem Buch)
  api_key.py  API-Schlüssel bereinigen und Probleme beschreiben
  client.py   HTTP-Aufrufe, Verbindungstest, Fehlertexte
  limit.py    Token-Grenze: einstellen, erkennen, in Zeichen umrechnen
  embed.py    Vektoren für Schreibhilfe und Suche
  rerank.py   Stellen danach ordnen, wie gut sie eine Frage beantworten
"""
from .api_key import ApiKeyError
from .client import LLMAnswerError, ask, check, error_text, models, settings
from .embed import EmbedError, embed, embed_check, embed_model, embed_ready
from .limit import room
from .prompts import chat_messages, choose_messages, code_change_messages, code_text_messages, fill_messages, hint_messages, place_messages, rephrase_messages, result_messages, section_messages, task_messages, term_messages, translate_messages
from .rerank import RerankError, rerank, rerank_ready

__all__ = ["ApiKeyError", "RerankError", "EmbedError", "LLMAnswerError", "ask", "chat_messages", "choose_messages", "check", "code_change_messages", "code_text_messages", "embed", "embed_check", "embed_model", "embed_ready",
           "error_text", "hint_messages", "place_messages", "models", "rephrase_messages", "rerank", "rerank_ready", "room", "result_messages", "section_messages", "settings", "fill_messages", "task_messages", "term_messages", "translate_messages"]
