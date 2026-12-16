"""Optional rewording by a small model on this computer. Every reply is checked."""

from __future__ import annotations

import re
from collections import Counter

import httpx

URL = "http://127.0.0.1:11434/api/chat"  # local only: recipes never leave this computer
MODELS = ("qwen2.5:7b", "qwen2.5:3b")  # the first installed one is used
TIMEOUT_SECONDS = 90
SYSTEM = (
    "Sen bir çelik boru fabrikasında çalışan mühendis için yazan bir yardımcısın. Sana verilen "
    "metni Türkçe, akıcı ve en çok altı cümleyle yeniden yaz. Bütün sayıları ve birimleri aynen "
    "koru, yeni sayı, neden veya öneri ekleme. Parantezli etkileri, örneğin 'C (+12 MPa)', "
    "harfi harfine yaz. Artış veya azalış yorumu yapma. Uyarı varsa mutlaka belirt. "
    "Yalnız metni yaz."
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
# An effect such as "C (+12 MPa)" may only be repeated whole: label, sign and value together.
EFFECT = re.compile(r"[^,:()]+\([+-]\d+ mpa\)")
# Claims the calculation never makes, and verbs a small model attached to the wrong direction.
FORBIDDEN = re.compile(
    r"garanti|onaylı|kesinlikle|uygundur|güvenle|öner|yüksel|düşü|düşür|artır|azal|neden ol",
    re.IGNORECASE,
)
FOREIGN_SCRIPT = re.compile(r"[\u0400-\u04ff\u0600-\u06ff\u3000-\u9fff\uac00-\ud7af]")


WARNED = re.compile(r"(\d+) uyarı var")
CAVEAT = "neden-sonuç kanıtı değildir"


def _plain(text: str) -> str:
    """Ignore differences in letter case and in the kind of dash."""
    return text.translate(str.maketrans("−–—", "---")).casefold()


def accepted(reply: str, source: str, required: dict[str, str], keep: tuple[str, ...] = ()) -> bool:
    """True if the reply adds no number, keeps the results and makes no new claim.

    `required` maps a word to the number that must be the first number after it, so swapped
    tensile and yield values are refused. Every phrase in `keep` must appear as it is.
    """
    reply = _plain(reply)
    for phrase in map(_plain, keep):
        if phrase not in reply:
            return False
        reply = reply.replace(f"{phrase}dur", "").replace(phrase, "")
    if not reply.strip() or FORBIDDEN.search(reply) or FOREIGN_SCRIPT.search(reply):
        return False
    facts, text = _plain(source), _plain(reply)
    for effect in dict.fromkeys(match.strip() for match in EFFECT.findall(facts)):
        extra = text.count(effect) - facts.count(effect)
        if extra > 0:
            return False
        facts, text = facts.replace(effect, ""), text.replace(effect, "")
    if Counter(NUMBER.findall(text)) - Counter(NUMBER.findall(facts)):
        return False
    warned = WARNED.search(facts)
    if warned and not re.search(rf"\b{warned[1]} (?:adet )?uyarı(?!\s*(?:yok|bulunm))", text):
        return False
    if CAVEAT in facts and CAVEAT not in text:
        return False
    for word, number in required.items():
        position = _plain(reply).find(_plain(word))
        following = NUMBER.search(_plain(reply), position) if position >= 0 else None
        if following is None or following.group() != number:
            return False
    return True


def reword(
    source: str,
    required: dict[str, str],
    client: httpx.Client | None = None,
    keep: tuple[str, ...] = (),
) -> str | None:
    """Return a checked rewording, or None: the caller then shows the source text."""
    # trust_env=False: a configured proxy must not receive the recipe.
    own = client or httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False)
    try:
        for model in MODELS:
            response = own.post(URL, json=_request(model, source, keep))
            if response.status_code != httpx.codes.NOT_FOUND:  # 404: model not installed
                break
        response.raise_for_status()
        reply = response.json()["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return None
    finally:
        if client is None:
            own.close()
    return reply if accepted(reply, source, required, keep) else None


def _request(model: str, source: str, keep: tuple[str, ...] = ()) -> dict:
    system = " ".join([SYSTEM, *(f"Şu ifadeyi harfi harfine koru: '{part}'." for part in keep)])
    return {
        "model": model,
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": 500},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": source},
        ],
    }
