#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Split prompts/prompt.txt (dash-separated blocks) into prompts/prompts.json."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# A separator line is only ASCII hyphens (3+), optional surrounding whitespace,
# optional trailing whitespace after dashes (e.g. "---- ").
SEP_RE = re.compile(r"^[ \t]*-{3,}[ \t]*$")
CONFIG_HEADER_RE = re.compile(r"^\s*configuration:\s*$", re.I)
CONFIG_ITEM_RE = re.compile(r"^\s*-\s*([^:]+?):\s*(.+)$")
# Line begins with optional indent, word "Use", setting name token, remainder is value.
USE_LINE_RE = re.compile(r"^\s*[Uu]se\s+(\S+)\s+(.+)$")
ONLY_STEPS_HEADER_RE = re.compile(r"^\s*only\s+perform\s+these\s+steps:\s*$", re.I)
STEP_BULLET_RE = re.compile(r"^\s*-\s*(\S+)")


def _label_to_snake_key(label: str) -> str:
    """Normalize a bullet label ('Domain name') to a snake_case key ('domain_name')."""
    slug = re.sub(r"[^\w\s-]+", "", label, flags=re.UNICODE).strip().lower()
    slug = re.sub(r"[\s\-/]+", "_", slug)
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug or slugify_fallback(label)


def slugify_fallback(label: str) -> str:
    return "_".join(
        tok.lower()
        for tok in re.findall(r"[A-Za-z0-9]+(?:/[A-Za-z0-9.-]+)?", label)
        if tok
    )


def extract_configuration(prompt_text: str) -> list[dict[str, str]] | None:
    """
    If the prompt contains a 'Configuration:' section, capture following
    bullets of the form '- Label: Value' as a list of dicts:

        [{"label": ..., "value": ..., "key": ...}, ...]
    """
    lines = prompt_text.splitlines()
    configs: list[dict[str, str]] = []

    i = 0
    while i < len(lines):
        if CONFIG_HEADER_RE.match(lines[i]):
            i += 1
            while i < len(lines) and not lines[i].strip():
                i += 1
            while i < len(lines):
                m = CONFIG_ITEM_RE.match(lines[i])
                if not m:
                    break
                label = m.group(1).strip()
                value = m.group(2).strip()
                key = _label_to_snake_key(label)
                entry: dict[str, str] = {"label": label, "value": value}
                if key:
                    entry["key"] = key
                configs.append(entry)
                i += 1
            break
        i += 1

    return configs if configs else None


def _clean_trailing_sentence_period(text: str) -> str:
    """Trim whitespace and a single stylistic '.' that ends ``Use KEY value.`` directives."""
    s = text.strip()
    if len(s) > 1 and s.endswith("."):
        return s[:-1].rstrip()
    return s


def extract_use_properties(prompt_text: str) -> list[dict[str, str]] | None:
    """
    Capture lines whose first word (after indentation) is ``Use``::

        [{"key": "<token_after_Use>", "value": "<remainder>"}, ...]

    The token keeps the spelling from ``prompt.txt`` (e.g. ``domain_name``, ``POPULATION_SIZE``).
    """
    rows: list[dict[str, str]] = []
    for line in prompt_text.splitlines():
        m = USE_LINE_RE.match(line)
        if not m:
            continue
        rows.append(
            {"key": m.group(1).strip(), "value": _clean_trailing_sentence_period(m.group(2))},
        )
    return rows if rows else None


def extract_only_perform_steps(prompt_text: str) -> list[str] | None:
    """
    After a line matching ``Only perform these steps:`` (case insensitive),
    capture following ``- step_name`` bullets until a non-bullet line.
    """
    lines = prompt_text.splitlines()

    i = 0
    while i < len(lines):
        if ONLY_STEPS_HEADER_RE.match(lines[i]):
            i += 1
            while i < len(lines) and not lines[i].strip():
                i += 1
            steps: list[str] = []
            while i < len(lines):
                m = STEP_BULLET_RE.match(lines[i])
                if not m:
                    break
                steps.append(m.group(1))
                i += 1
            return steps if steps else None
        i += 1

    return None


def prompt_to_record(prompt_text: str, ordinal: int) -> dict[str, object]:
    record: dict[str, object] = {
        "id": ordinal + 1,
        "text": prompt_text,
    }
    cfg = extract_configuration(prompt_text)
    props_use = extract_use_properties(prompt_text)
    props_steps = extract_only_perform_steps(prompt_text)

    structured_props: dict[str, object] = {}
    if cfg is not None:
        structured_props["configuration"] = cfg
    if props_use is not None:
        structured_props["use"] = props_use
    if props_steps is not None:
        structured_props["only_perform_steps"] = props_steps
    if structured_props:
        record["properties"] = structured_props
    return record


def parse_prompt_txt(text: str) -> list[str]:
    buffer: list[str] = []
    chunks: list[str] = []
    for line in text.splitlines():
        if SEP_RE.match(line):
            if buffer:
                chunks.append("\n".join(buffer).strip())
                buffer = []
        else:
            buffer.append(line)
    if buffer:
        chunks.append("\n".join(buffer).strip())
    return [c for c in chunks if c]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path(__file__).with_name("prompt.txt"),
        help="Path to prompt.txt (default: alongside this script)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (default: prompts.json next to input)",
    )
    args = parser.parse_args()
    out = args.output or args.input.with_name("prompts.json")

    text = args.input.read_text(encoding="utf-8")
    prompts_text = parse_prompt_txt(text)
    data = {
        "prompts": [prompt_to_record(t, i) for i, t in enumerate(prompts_text)],
        "count": len(prompts_text),
        "source": str(args.input.name),
    }
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(prompts_text)} prompts to {out}")


if __name__ == "__main__":
    main()
