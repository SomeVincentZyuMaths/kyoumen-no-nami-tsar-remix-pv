"""Step 1: Separate vocals from the remix track using Demucs (cached in temp dir)."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("TORCH_HOME", r"D:\cache\torch")
os.environ.setdefault("HF_HOME", r"D:\cache\huggingface")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUDIO = ROOT / "music" / "518090801 - 鏡面の波 (TSAR Remix).mp3"
DEFAULT_TMP = Path(os.environ.get("TSAR_LYRIC_TMP", r"D:\temp\gemini\tsar-lyric-align"))


def separate_vocals(audio_path: Path, out_dir: Path, model: str = "htdemucs", force: bool = False) -> Path:
    """Run demucs two-stems=vocals and return path to vocals.wav."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem_wav = out_dir / model / audio_path.stem / "vocals.wav"
    if stem_wav.exists() and stem_wav.stat().st_size > 1_000_000 and not force:
        print(f"[vocals] Reusing cached vocals: {stem_wav}")
        return stem_wav

    # Convert input mp3 to wav via ffmpeg first so demucs does not depend on torchaudio mp3 backend
    input_wav = out_dir / f"{audio_path.stem}.input.wav"
    if not input_wav.exists() or force:
        print(f"[vocals] Decoding {audio_path.name} to WAV via ffmpeg...")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(audio_path), "-ar", "44100", "-ac", "2", str(input_wav)],
            check=True,
        )

    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[vocals] Running Demucs ({model}) on device={device}...")
    cmd = [
        sys.executable,
        "-m",
        "demucs.separate",
        "--two-stems",
        "vocals",
        "-n",
        model,
        "-d",
        device,
        "-o",
        str(out_dir),
        str(input_wav),
    ]
    subprocess.run(cmd, check=True)

    produced = out_dir / model / input_wav.stem / "vocals.wav"
    if not produced.exists():
        raise FileNotFoundError(f"Expected demucs output not found: {produced}")
    stem_wav.parent.mkdir(parents=True, exist_ok=True)
    if produced != stem_wav:
        produced.replace(stem_wav)
        no_vocals_src = produced.with_name("no_vocals.wav")
        if no_vocals_src.exists():
            no_vocals_src.replace(stem_wav.with_name("no_vocals.wav"))
    print(f"[vocals] Saved: {stem_wav}")
    return stem_wav


def main() -> None:
    parser = argparse.ArgumentParser(description="Separate vocals from audio using Demucs.")
    parser.add_argument("--audio", type=Path, default=DEFAULT_AUDIO)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_TMP / "demucs")
    parser.add_argument("--model", default="htdemucs")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    separate_vocals(args.audio, args.out_dir, model=args.model, force=args.force)


if __name__ == "__main__":
    main()
