"""Verify generated karaoke lyric files for monotonicity, non-overlap, and completeness."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "lyric" / "逐字bygemini"


def verify(out_dir: Path = OUT_DIR) -> None:
    json_path = out_dir / "518090801.karaoke.json"
    lrc_path = out_dir / "518090801.ja.enhanced.lrc"
    ass_path = out_dir / "518090801.bilingual.ass"

    for p in (json_path, lrc_path, ass_path):
        if not p.exists() or p.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty output: {p}")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    lines = data["lines"]
    assert len(lines) == 35, f"Expected 35 lines, got {len(lines)}"

    prev_line_end = 0.0
    total_chars = 0
    scores: list[float] = []
    for ln in lines:
        assert ln["start"] >= prev_line_end - 1e-6, (
            f"Line {ln['index']} overlaps previous: {ln['start']} < {prev_line_end}"
        )
        assert ln["end"] >= ln["start"], f"Line {ln['index']} has end < start"
        prev_char_end = ln["start"]
        for ch in ln["chars"]:
            assert ch["start"] >= prev_char_end - 1e-6, (
                f"Char '{ch['char']}' in line {ln['index']} non-monotonic: {ch['start']} < {prev_char_end}"
            )
            assert ch["end"] >= ch["start"], f"Char '{ch['char']}' has end < start"
            prev_char_end = ch["end"]
            total_chars += 1
            scores.append(ch["score"])
        prev_line_end = ln["end"]

    avg_score = sum(scores) / max(1, len(scores))
    print(f"[verify] OK: {len(lines)} lines, {total_chars} chars, 0 overlaps, avg_score={avg_score:.3f}")
    print(f"[verify] Files verified in: {out_dir}")


if __name__ == "__main__":
    try:
        verify()
    except Exception as exc:
        print(f"[verify] FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
