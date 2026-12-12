"""Optional Featherless rephrasing with a closed set of allowed sentence edits."""

import asyncio
import os
import re

import httpx

ENDPOINT = "https://api.featherless.ai/v1/chat/completions"
MODEL = "Qwen/Qwen2.5-7B-Instruct"
# Prefix changes leave the subject, side, measurement and units bound together.
PHRASES = {
    "BUY order filled ": "Your buy order filled ",
    "SELL order filled ": "Your sell order filled ",
    "Unfilled quantity: ": "Units left unfilled at submission: ",
    "Fills: ": "The trades occurred in this order: ",
    "Average fill price: ": "Average price per unit: ",
    "Reference price: ": "The comparison price at arrival was ",
    "Slippage: ": "Execution cost relative to that price: ",
    "Spread cost: ": "Cost of crossing the spread: ",
    "Depth cost: ": "Additional cost from book depth: ",
    "Five-tick impact: ": "Signed price movement after five simulation ticks: ",
}
VALUE = re.compile(r"₹?-?\d+(?:\.\d+)?(?: bps)?")


def _choices(text: str) -> list[tuple[str, str]]:
    options = []
    for sentence in text.split(". "):
        prefix = "At submission: " if sentence.startswith("At submission: ") else ""
        body = sentence.removeprefix(prefix)
        for source, target in PHRASES.items():
            if body.startswith(source):
                options.append((sentence, prefix + target + body[len(source):]))
                break
        else:
            return []
    return options


async def narrate(text: str, numbers: dict[str, str]) -> str | None:
    """Only accept verified phrase substitutions in their original positions."""
    key = os.getenv("FEATHERLESS_API_KEY")
    if not key or len(text) > 1400 or VALUE.findall(text) != list(numbers.values()):
        return None
    options = _choices(text)
    if not options:
        return None
    instruction = (
        "You are a copy editor for a simulated exchange. Use only the two supplied "
        "paragraphs. Choose the clearer version of each sentence in order. "
        "You MUST use the approved replacement for the first sentence. "
        "For the rest, copy either the original or its corresponding approved "
        "replacement exactly. Do not calculate, change punctuation, add formatting, "
        "or add any commentary. Return one paragraph only."
    )
    prompt = (
        f"Original:\n{text}\n\nApproved replacements:\n"
        + ". ".join(alt for _, alt in options)
    )
    try:
        async with asyncio.timeout(20), httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                ENDPOINT, headers={"Authorization": "Bearer " + key},
                json={"model": MODEL, "temperature": 0, "max_tokens": 600,
                      "messages": [{"role": "system", "content": instruction},
                                   {"role": "user", "content": prompt}]},
            )
            response.raise_for_status()
            candidate = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, IndexError):
        return None
    if not isinstance(candidate, str):
        return None
    candidate = candidate.strip()
    lines = candidate.split(". ")
    if candidate == text or len(lines) != len(options):
        return None
    if any(line not in pair for line, pair in zip(lines, options, strict=True)):
        return None
    return candidate
