"""Ask the local model which field an unrecognised column might be. Only a proposal.

The model sees headers and the size of the numbers, never the cells. Its answer is limited to
known fields, must fit the numbers, and is used only after a person confirms it.
"""

from __future__ import annotations

import json

import httpx
import pandas as pd

from steelpipe.data.intake import ALIASES, is_other, plausible
from steelpipe.narrative.ollama_client import MODELS, TIMEOUT_SECONDS, URL

NONE = "none"
MEANING = {
    "c": "carbon content", "mn": "manganese content", "si": "silicon content",
    "cr": "chromium content", "mo": "molybdenum content", "v": "vanadium content",
    "ni": "nickel content", "cu": "copper content",
    "grade": "steel grade name", "furnace": "name of the furnace",
    "draw_machine": "name of the cold drawing machine",
    "deformation": "amount of cold drawing (reduction or strain)",
    "furnace_temp": "annealing or normalizing furnace temperature",
    "furnace_speed": "speed of the pipe through the furnace",
    "uts": "ultimate tensile strength", "ys": "yield strength or 0.2% proof stress",
}  # fmt: skip
SYSTEM = (
    "You match column headers of steel test tables to fields. Headers can be in any language or "
    "abbreviated. For every column answer one field name from the list, or 'none'. Answer "
    "'none' for other properties such as elongation, hardness, impact or fatigue, for other "
    "elements such as S, P, N, Al, Ti or Nb, for other heat treatments such as quenching or "
    "tempering, for sizes and identifiers, and whenever you are not sure."
)
MAX_COLUMNS = 40
MAX_HEADER = 60


def propose(
    columns: pd.DataFrame,
    taken: set[str],
    client: httpx.Client | None = None,
    models: tuple[str, ...] = MODELS,
) -> dict[str, str] | None:
    """Field per column, or None if no local model answered. `columns` comes from `profile`."""
    asked = columns[[not is_other(name) for name in columns.index]].head(MAX_COLUMNS)
    free = [field for field in ALIASES if field not in taken]
    if asked.empty or not free:
        return {}
    own = client or httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False)
    try:
        for model in models:
            response = own.post(URL, json=_request(model, asked, free))
            if response.status_code != httpx.codes.NOT_FOUND:
                break
        response.raise_for_status()
        answer = json.loads(response.json()["message"]["content"])
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return None
    finally:
        if client is None:
            own.close()
    return _checked(answer, asked, free)


def _request(model: str, asked: pd.DataFrame, free: list[str]) -> dict:
    lines = []
    for number, (name, facts) in enumerate(asked.iterrows(), start=1):
        size = (
            f"numbers {facts['min']:g} to {facts['max']:g}" if facts["numeric"] >= 0.5 else "text"
        )
        lines.append(
            f"column_{number}: {json.dumps(str(name)[:MAX_HEADER], ensure_ascii=False)}, {size}"
        )
    keys = [f"column_{number}" for number in range(1, len(asked) + 1)]
    fields = "\n".join(f"{field}: {MEANING[field]}" for field in free)
    return {
        "model": model,
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": 1200},
        "format": {
            "type": "object",
            "properties": {key: {"type": "string", "enum": [*free, NONE]} for key in keys},
            "required": keys,
        },
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Fields:\n{fields}\n\nColumns:\n" + "\n".join(lines)},
        ],
    }


def _checked(answer: object, asked: pd.DataFrame, free: list[str]) -> dict[str, str]:
    """Keep known fields that fit the numbers; a field proposed twice is dropped."""
    if not isinstance(answer, dict):
        return {}
    found = {}
    for number, (name, facts) in enumerate(asked.iterrows(), start=1):
        field = answer.get(f"column_{number}")
        if field in free and plausible(field, facts):
            found[str(name)] = field
    fields = list(found.values())
    return {name: field for name, field in found.items() if fields.count(field) == 1}
