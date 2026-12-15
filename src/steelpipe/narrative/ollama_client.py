"""Optional rewording by a small model on this computer. Every reply is checked."""

from __future__ import annotations

import re
from collections import Counter

import httpx

URL = "http://127.0.0.1:11434/api/chat"  # local only: recipes never leave this computer
MODEL = "qwen2.5:3b"
TIMEOUT_SECONDS = 60
SYSTEM = (
    "Sen bir çelik boru fabrikasında çalışan mühendis için yazan bir yardımcısın. Sana verilen "
    "metni Türkçe, akıcı ve en çok altı cümleyle yeniden yaz. Bütün sayıları ve birimleri aynen "
    "koru, yeni sayı, neden veya öneri ekleme. Parantezli etkileri, örneğin 'C (+12 MPa)', "
    "harfi harfine yaz. Artış veya azalış yorumu yapma. Uyarı varsa mutlaka belirt. "
    "Yalnız metni yaz."
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
# An effect such as "C (+12 MPa)" may only be repeated whole: label, sign and value together.
EFFECT = re.compile(r"[^,:.()]+\([+−]\d+ MPa\)")
# Claims the calculation never makes, and verbs a small model attached to the wrong direction.
FORBIDDEN = re.compile(
    r"garanti|onaylı|kesinlikle|uygundur|güvenle|öner|yüksel|düşü|düşür|artır|azal|neden ol",
    re.IGNORECASE,
)
FOREIGN_SCRIPT = re.compile(r"[\u0400-\u04ff\u0600-\u06ff\u3000-\u9fff\uac00-\ud7af]")


def accepted(reply: str, source: str, required: dict[str, str]) -> bool:
    """True if the reply adds no number, keeps the results and makes no new claim.

    `required` maps a word to the number that must be the first number after it, so swapped
    tensile and yield values are refused.
    """
    if not reply.strip() or FORBIDDEN.search(reply) or FOREIGN_SCRIPT.search(reply):
        return False
    facts, text = source, reply
    for effect in dict.fromkeys(match.strip() for match in EFFECT.findall(source)):
        extra = text.count(effect) - source.count(effect)
        if extra > 0:
            return False
        facts, text = facts.replace(effect, ""), text.replace(effect, "")
    if Counter(NUMBER.findall(text)) - Counter(NUMBER.findall(facts)):
        return False
    if "uyarı var" in source and "uyarı" not in reply.casefold():
        return False
    for word, number in required.items():
        position = reply.casefold().find(word.casefold())
        following = NUMBER.search(reply, position) if position >= 0 else None
        if following is None or following.group() != number:
            return False
    return True


def reword(source: str, required: dict[str, str], client: httpx.Client | None = None) -> str | None:
    """Return a checked rewording, or None: the caller then shows the source text."""
    body = {
        "model": MODEL,
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": 500},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": source},
        ],
    }
    try:
        if client is None:
            # trust_env=False: a configured proxy must not receive the recipe.
            with httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False) as local:
                response = local.post(URL, json=body)
        else:
            response = client.post(URL, json=body)
        response.raise_for_status()
        reply = response.json()["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return None
    return reply if accepted(reply, source, required) else None
