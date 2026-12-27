"""Anti-repetition & perceptual visual diversity guard across scenes."""

from __future__ import annotations

from mve_v2.config import AssetRecord


def dhash_distance(hex_a: str, hex_b: str) -> int:
    """Compute Hamming distance between two 64-bit hexadecimal dHash strings."""
    if not hex_a or not hex_b:
        return 64
    return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()


def compute_repetition_penalty(
    candidate: AssetRecord,
    selected_assets: list[AssetRecord],
) -> tuple[float, list[str]]:
    """Return penalty in [0, 1] (0 = fresh/unique, 1 = duplicate) plus hard reject reasons."""
    if not selected_assets:
        return 0.0, []

    rejects: list[str] = []
    penalty = 0.0
    for idx, prev in enumerate(selected_assets):
        is_adjacent = idx == len(selected_assets) - 1
        if candidate.asset_id == prev.asset_id or candidate.sha256 == prev.sha256:
            rejects.append(f"exact_duplicate_of_{prev.asset_id}")
            return 1.0, rejects
        dist = dhash_distance(candidate.perceptual_hash, prev.perceptual_hash)
        if dist <= 6:
            rejects.append(f"near_duplicate_dhash(dist={dist}, with={prev.asset_id})")
            return 0.9, rejects
        if is_adjacent and candidate.source_id == prev.source_id:
            rejects.append(f"adjacent_source_id_repeat({candidate.source_id})")
            return 0.85, rejects
        if dist <= 14:
            penalty = max(penalty, 0.35 if is_adjacent else 0.18)

    # Light preference gradient for diverse asset families across scenes
    same_provider_count = sum(1 for p in selected_assets if p.provider == candidate.provider and candidate.source_type == p.source_type)
    if candidate.source_type == "procedural_video" and same_provider_count >= 2:
        penalty = max(penalty, 0.22)

    return round(min(1.0, penalty), 4), rejects
