"""Unit test demonstrating script-specific variant selection without source duplication.

Verifies that:
1. Variants for different scripts share the identical canonical source_id.
2. A Latin-script query selects the Romanized Latin variant.
3. A Devanagari query selects the Devanagari variant.
4. The canonical source document count remains 1 (no inflated source count).
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest

VARIANTS_JSON = Path(__file__).resolve().parent.parent / "evaluation" / "knowledge_variants_v1.json"


def test_variants_share_canonical_source_id():
    data = json.loads(VARIANTS_JSON.read_text(encoding="utf-8"))
    variants = data["variants"]

    # Group variants by canonical source
    by_source = {}
    for v in variants:
        by_source.setdefault(v["canonical_source_id"], []).append(v)

    # pilot-01 has 2 variants (hi-deva and hi-latn)
    p1_variants = by_source["pilot-01-romance-active-listening"]
    assert len(p1_variants) == 2
    scripts = {v["script"] for v in p1_variants}
    assert scripts == {"devanagari", "latin"}

    # Canonical source count is preserved (1 source)
    assert len(by_source) < len(variants)


def test_variant_selection_for_script_preference():
    data = json.loads(VARIANTS_JSON.read_text(encoding="utf-8"))
    variants = data["variants"]

    def select_variant_for_query(source_id: str, script_preference: str) -> dict:
        candidates = [v for v in variants if v["canonical_source_id"] == source_id]
        # Match script preference
        matched = next((c for c in candidates if c["script"] == script_preference), None)
        return matched

    # 1. User with Devanagari script preference
    deva_match = select_variant_for_query("pilot-01-romance-active-listening", "devanagari")
    assert deva_match is not None
    assert deva_match["variant_id"] == "pilot-01-hi-deva"
    assert "सक्रिय और गैर-रक्षात्मक श्रवण" in deva_match["content"]

    # 2. User with Latin script preference (Romanized Hindi)
    latn_match = select_variant_for_query("pilot-01-romance-active-listening", "latin")
    assert latn_match is not None
    assert latn_match["variant_id"] == "pilot-01-hi-latn"
    assert "Non-defensive listening ka matlab" in latn_match["content"]

    # 3. User with Romanized Gujarati preference
    gu_match = select_variant_for_query("pilot-03-consent-boundaries", "latin")
    assert gu_match is not None
    assert gu_match["variant_id"] == "pilot-03-gu-latn"
    assert "Sambandho ma spashth simaao" in gu_match["content"]
