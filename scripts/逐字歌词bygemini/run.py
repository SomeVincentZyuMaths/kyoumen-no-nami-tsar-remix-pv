"""One-shot entry point: separate vocals (cached) -> force-align lyrics -> export karaoke files."""
from __future__ import annotations

import argparse
from pathlib import Path

from align_lyrics import DEFAULT_JA_LRC, DEFAULT_OUT_DIR, DEFAULT_ZH_LRC, align_all
from separate_vocals import DEFAULT_AUDIO, DEFAULT_TMP, separate_vocals


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate char-level karaoke lyrics from audio + LRC.")
    parser.add_argument("--audio", type=Path, default=DEFAULT_AUDIO)
    parser.add_argument("--ja-lrc", type=Path, default=DEFAULT_JA_LRC)
    parser.add_argument("--zh-lrc", type=Path, default=DEFAULT_ZH_LRC)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--tmp-dir", type=Path, default=DEFAULT_TMP)
    parser.add_argument("--force-demucs", action="store_true", help="Re-run Demucs even if vocals.wav exists")
    args = parser.parse_args()

    vocals = separate_vocals(args.audio, args.tmp_dir / "demucs", force=args.force_demucs)
    align_all(vocals, args.ja_lrc, args.zh_lrc, args.out_dir)


if __name__ == "__main__":
    main()
