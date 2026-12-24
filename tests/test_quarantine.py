"""Tests for quarantine-then-promote draft handling."""

from __future__ import annotations

import hashlib
import json

from skillarum.quarantine import (
    confirm_quarantined_draft,
    quarantine_refreshed_draft,
)


def _sha(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def test_quarantine_leaves_canonical_untouched(tmp_path):
    cache = tmp_path / "drafts" / "x.json"
    canonical = {"draft": {"body": "v1"}, "draft_sha256": "a" * 64}
    cache.parent.mkdir()
    cache.write_text(json.dumps(canonical), encoding="utf-8")

    refreshed = {"body": "refreshed body"}
    slot = quarantine_refreshed_draft(
        cache, refreshed, "f" * 64, canonical["draft_sha256"]
    )
    assert slot.is_file()
    record = json.loads(slot.read_text())
    assert record["confirmations"] == 1
    assert json.loads(cache.read_text())["draft"] == {"body": "v1"}  # canonical intact


def test_promotion_after_two_clean_confirmations(tmp_path):
    cache = tmp_path / "drafts" / "x.json"
    canonical = {"draft": {"body": "v1"}, "draft_sha256": "a" * 64}
    cache.parent.mkdir()
    cache.write_text(json.dumps(canonical))
    refreshed = {"body": "refreshed body"}
    refreshed_hash = "b" * 64
    slot = quarantine_refreshed_draft(
        cache,
        refreshed,
        refreshed_hash,
        canonical["draft_sha256"],
    )
    # Quarantine itself is confirmation 1; one clean confirm reaches threshold.
    first = confirm_quarantined_draft(cache, refreshed_hash)
    assert first["promoted"] is True
    assert first["confirmations"] == 2
    assert not slot.exists()
    promoted = json.loads(cache.read_text())
    assert promoted["draft"] == refreshed


def test_different_refresh_hash_discards_stale_slot(tmp_path):
    cache = tmp_path / "drafts" / "x.json"
    canonical = {"draft": {"body": "v1"}, "draft_sha256": "a" * 64}
    cache.parent.mkdir()
    cache.write_text(json.dumps(canonical))
    quarantine_refreshed_draft(cache, {"body": "r1"}, "f" * 64, "a" * 64)
    state = confirm_quarantined_draft(cache, "0" * 64)  # different hash
    assert state == {"promoted": False, "confirmations": 0, "stale": True}
    slot = tmp_path / "drafts" / "x.quarantine.json"
    assert not slot.exists()
    assert json.loads(cache.read_text())["draft"] == {"body": "v1"}


def test_promotion_after_hash_change_keeps_sha_bound_to_payload(tmp_path):
    """Negative control: the pre-fix code promoted old bytes under the new
    digest; promotion must pair payload bytes with their own sha256."""
    cache = tmp_path / "drafts" / "x.json"
    canonical = {"draft": {"body": "v1"}, "draft_sha256": "a" * 64}
    cache.parent.mkdir()
    cache.write_text(json.dumps(canonical))
    first_payload = {"body": "r1"}
    quarantine_refreshed_draft(cache, first_payload, "f" * 64, "a" * 64)
    stale = confirm_quarantined_draft(cache, "0" * 64)
    assert stale.get("stale") is True
    refreshed = {"body": "r2"}
    refreshed_hash = _sha(refreshed)
    quarantine_refreshed_draft(cache, refreshed, refreshed_hash, "a" * 64)
    state = confirm_quarantined_draft(cache, refreshed_hash)
    assert state["promoted"] is True
    promoted = json.loads(cache.read_text())
    assert promoted["draft"] == refreshed
    assert promoted["draft_sha256"] == refreshed_hash
    assert _sha(promoted["draft"]) == promoted["draft_sha256"]


def test_confirm_without_quarantine_is_noop(tmp_path):
    cache = tmp_path / "drafts" / "x.json"
    cache.parent.mkdir()
    cache.write_text(json.dumps({"draft": {}, "draft_sha256": "a"}))
    state = confirm_quarantined_draft(cache, "f" * 64)
    assert state == {"promoted": False, "confirmations": 0}


class _VariantGenerator:
    name = "variant"
    requires_retrieval = False

    def __init__(self, marker: str) -> None:
        self.marker = marker

    def cache_key(self) -> str:
        return "variant-v1"

    def generate(self, corpus):
        from skillarum.models import SkillDraft

        body = (
            f"# {corpus.skill_name}\n\n"
            f"Draft marker: {self.marker}\n\n"
            "## Semantic knowledge\n\nReference content.\n\n"
            "## Procedural guidance\n\nReview before use.\n\n"
            "## Verification\n\nCheck the source.\n\n"
            "## Provenance\n\nHashed sources.\n"
        )
        return SkillDraft(
            name=corpus.skill_name,
            description="Variant generator",
            body=body,
            source_urls=corpus.source_urls,
            generator=self.name,
        )


def test_refresh_quarantines_then_promotes_divergent_draft(httpserver, tmp_path):
    """Pipeline wiring: the first divergent refresh is held in a quarantine
    slot while the canonical draft cache stays untouched; the second identical
    regeneration promotes it and clears the slot."""
    from werkzeug.wrappers import Response

    from skillarum.models import CrawlConfig, SourceProfile, TargetSpec
    from skillarum.pipeline import run_profile

    state = {"text": "original"}

    def page_handler(_request):  # type: ignore[no-untyped-def]
        return Response(
            f"<html><head><title>T</title></head><body><main>"
            f"{state['text']}</main></body></html>",
            content_type="text/html",
        )

    httpserver.expect_request("/page").respond_with_handler(page_handler)
    profile = SourceProfile(
        id="quarantine",
        name="Quarantine",
        base_url=httpserver.url_for("/"),
        crawl=CrawlConfig(respect_robots=False, allow_private_hosts=True),
        targets=(TargetSpec(id="t", name="T", urls=("/page",)),),
    )
    generator = _VariantGenerator("old")
    run_profile(profile, output_dir=tmp_path, generator=generator)
    canonical = next((tmp_path / ".cache" / "drafts").glob("*.canonical"))
    canonical_bytes = canonical.read_bytes()

    state["text"] = "updated"
    generator.marker = "new"
    first = run_profile(profile, output_dir=tmp_path, refresh=True, generator=generator)

    slots = list((tmp_path / ".cache" / "drafts").glob("*.quarantine.json"))
    assert len(slots) == 1
    slot = json.loads(slots[0].read_text())
    assert "new" in slot["refreshed_draft_payload"]["body"]
    assert canonical.read_bytes() == canonical_bytes
    assert "old" in first[0].read_text(encoding="utf-8")
    assert "new" not in first[0].read_text(encoding="utf-8")

    second = run_profile(
        profile, output_dir=tmp_path, refresh=True, generator=generator
    )
    assert not list((tmp_path / ".cache" / "drafts").glob("*.quarantine.json"))
    assert "new" in second[0].read_text(encoding="utf-8")
    assert "new" in json.loads(canonical.read_text())["draft"]["body"]
