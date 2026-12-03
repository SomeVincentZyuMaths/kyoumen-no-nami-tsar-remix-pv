"""Step 2: Forced-align Japanese lyrics (char/word level) against separated vocals using MMS_FA."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

os.environ.setdefault("TORCH_HOME", r"D:\cache\torch")
os.environ.setdefault("HF_HOME", r"D:\cache\huggingface")

import numpy as np
import pykakasi
import torch
import torchaudio

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JA_LRC = ROOT / "lyric" / "518090801.ja.lrc"
DEFAULT_ZH_LRC = ROOT / "lyric" / "518090801.zh.lrc"
DEFAULT_AUDIO = ROOT / "music" / "518090801 - 鏡面の波 (TSAR Remix).mp3"
DEFAULT_TMP = Path(os.environ.get("TSAR_LYRIC_TMP", r"D:\temp\gemini\tsar-lyric-align"))
DEFAULT_VOCALS = DEFAULT_TMP / "demucs" / "htdemucs" / DEFAULT_AUDIO.stem / "vocals.wav"
DEFAULT_OUT_DIR = ROOT / "lyric" / "逐字bygemini"

STAMP_RE = re.compile(r"\[(\d+):(\d{1,2})(?:[.:](\d{1,3}))?\]")

# Manual reading overrides for lyrics where pykakasi's dictionary picks an alternative reading.
PHRASE_OVERRIDES: list[tuple[str, list[tuple[str, str]]]] = [
    ("受け止める", [("受", "u"), ("け", "ke"), ("止", "to"), ("め", "me"), ("る", "ru")]),
    ("彷徨っている", [("彷", "sa"), ("徨", "ma"), ("っ", "yo"), ("て", "tte"), ("い", "i"), ("る", "ru")]),
    ("凪ぐ", [("凪", "na"), ("ぐ", "gu")]),
    ("透き通る", [("透", "su"), ("き", "ki"), ("通", "to"), ("る", "oru")]),
    ("漂った", [("漂", "tada"), ("っ", "yo"), ("た", "tta")]),
    ("攫った", [("攫", "sa"), ("っ", "rat"), ("た", "ta")]),
    ("一欠片", [("一", "hito"), ("欠", "ka"), ("片", "ke")]),  # handled below as full 3-char
]

WORD_ROMA_OVERRIDES: dict[str, str] = {
    "受け止める": "uketomeru",
    "彷徨っている": "samayotteiru",
    "凪ぐ": "nagu",
    "透き通る": "sukitooru",
    "漂った": "tadayotta",
    "攫った": "saratta",
    "一欠片": "hitokakera",
    "それは": "sorewa",
    "言葉は": "kotobawa",
    "を": "o",
    "をすり": "osuri",
}

CHAR_MORA_HINTS: dict[str, int] = {
    "眠": 2, "閉": 1, "込": 2, "熱": 2, "水": 2, "際": 2, "漂": 3, "行": 1, "先": 2,
    "忘": 2, "日": 1, "々": 1, "溶": 1, "無": 1, "数": 2, "粒": 2, "夜": 2, "露": 2,
    "受": 1, "止": 1, "器": 3, "欠": 1, "一": 2, "片": 2, "探": 2, "夕": 2, "立": 2,
    "名": 1, "付": 1, "世": 1, "界": 2, "剥": 2, "時": 2, "波": 2, "指": 2, "隙": 2,
    "間": 1, "抜": 1, "消": 1, "形": 3, "変": 1, "繰": 2, "返": 2, "夢": 2, "私": 3,
    "繋": 2, "中": 2, "彷": 2, "徨": 2, "移": 2, "季": 1, "節": 2, "物": 2, "誰": 2,
    "思": 2, "言": 2, "葉": 1, "想": 2, "気": 1, "透": 1, "通": 2, "鏡": 3, "凪": 1,
    "面": 2, "完": 2, "璧": 2, "均": 2, "衡": 2, "永": 2, "遠": 2, "半": 2, "突": 1,
    "刺": 1, "雫": 3, "揺": 2, "舞": 2, "上": 1, "風": 2, "声": 2, "攫": 2, "少": 2,
    "迷": 2, "二": 2, "人": 2, "っ": 1, "ゃ": 0, "ゅ": 0, "ょ": 0,
}


@dataclass
class CharUnit:
    char: str
    roma: str
    start: float
    end: float
    score: float


@dataclass
class LineAlignment:
    index: int
    start: float
    end: float
    ja: str
    zh: str
    romaji: str
    chars: list[CharUnit]


def read_lrc(path: Path) -> list[tuple[float, str]]:
    rows: list[tuple[float, str]] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        marks = list(STAMP_RE.finditer(line))
        if not marks:
            continue
        text = line[marks[-1].end() :].strip()
        for m in marks:
            ms_str = m[3] or ""
            sec = int(m[1]) * 60 + int(m[2]) + (int(ms_str) / (10 ** len(ms_str)) if ms_str else 0.0)
            rows.append((sec, text))
    return sorted(rows, key=lambda x: x[0])


def load_cues(ja_path: Path, zh_path: Path, total_duration: float) -> list[tuple[float, float, str, str]]:
    ja_rows = read_lrc(ja_path)
    zh_map = dict(read_lrc(zh_path))
    cues: list[tuple[float, float, str, str]] = []
    for i, (t, s) in enumerate(ja_rows):
        if t < 10.0 or t >= 262.0 or not s or set(s) <= set("-— "):
            continue
        nxt = ja_rows[i + 1][0] if i + 1 < len(ja_rows) else total_duration
        end = min(nxt, t + 8.5, total_duration)
        zh = zh_map.get(t, "")
        cues.append((t, end, s, zh))
    return cues


def normalize_token_roma(orig: str, hepburn: str) -> str:
    if orig in WORD_ROMA_OVERRIDES:
        return WORD_ROMA_OVERRIDES[orig]
    r = hepburn.lower()
    r = re.sub(r"[^a-z]", "", r)
    if orig == "は":
        return "wa"
    if orig == "を":
        return "o"
    return r


def tokenize_ja_line(line: str, kks: pykakasi.kakasi) -> list[tuple[str, str]]:
    """Split a Japanese lyric line into (surface_token, clean_romaji) pairs."""
    # Pre-merge known multi-token expressions before pykakasi
    working = line
    placeholders: dict[str, tuple[str, str]] = {}
    for idx, (surf, roma) in enumerate(WORD_ROMA_OVERRIDES.items()):
        if len(surf) >= 2 and surf in working:
            key = f"@{idx}@"
            placeholders[key] = (surf, roma)
            working = working.replace(surf, f" {key} ")

    tokens: list[tuple[str, str]] = []
    for part in working.split():
        if part in placeholders:
            tokens.append(placeholders[part])
            continue
        converted = kks.convert(part)
        # Merge trailing 'っ' + next 't...' token if pykakasi split them
        merged: list[tuple[str, str]] = []
        for item in converted:
            orig = item["orig"]
            if orig in (" ", "　", "…", "・", "、", "。"):
                if merged:
                    prev_o, prev_r = merged[-1]
                    merged[-1] = (prev_o + orig, prev_r)
                else:
                    tokens.append((orig, ""))
                continue
            roma = normalize_token_roma(orig, item["hepburn"])
            if merged and merged[-1][0].endswith("っ") and merged[-1][1].endswith("tsu") and roma:
                prev_o, prev_r = merged[-1]
                merged[-1] = (prev_o + orig, prev_r[:-3] + roma[0] + roma)
            elif merged and roma == "":
                prev_o, prev_r = merged[-1]
                merged[-1] = (prev_o + orig, prev_r)
            else:
                merged.append((orig, roma))
        tokens.extend(merged)

    # Filter out empty/whitespace-only leading/trailing artifacts while keeping punctuation attached
    cleaned: list[tuple[str, str]] = []
    for orig, roma in tokens:
        if not roma and orig.strip() == "":
            continue
        if not roma and cleaned:
            cleaned[-1] = (cleaned[-1][0] + orig, cleaned[-1][1])
        else:
            cleaned.append((orig, roma))
    return cleaned


def load_wav_16k_mono(wav_path: Path) -> tuple[torch.Tensor, float]:
    """Decode any audio file via ffmpeg to 16kHz mono float32 tensor."""
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(wav_path),
        "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype="<f4").copy()
    tensor = torch.from_numpy(arr).unsqueeze(0)
    return tensor, len(arr) / 16000.0


def split_token_to_chars(orig: str, letter_spans: list[tuple[float, float, float]]) -> list[CharUnit]:
    """Distribute a token's aligned letter spans across its Japanese characters."""
    chars = [c for c in orig]
    if not chars:
        return []
    if not letter_spans:
        return [CharUnit(c, "", 0.0, 0.0, 0.0) for c in chars]

    # Punctuation / whitespace attached to token gets zero duration at the end
    audible_indices = [i for i, c in enumerate(chars) if c not in (" ", "　", "…", "・", "、", "。")]
    if not audible_indices:
        t0, t1 = letter_spans[0][0], letter_spans[-1][1]
        return [CharUnit(c, "", t0, t1, 0.0) for c in chars]

    weights = [max(0.4, float(CHAR_MORA_HINTS.get(chars[i], 1))) for i in audible_indices]
    total_w = sum(weights)
    n_letters = len(letter_spans)

    units: list[CharUnit] = []
    cum_w = 0.0
    prev_idx = 0
    audible_pos_map: dict[int, CharUnit] = {}
    for k, char_i in enumerate(audible_indices):
        cum_w += weights[k]
        if k == len(audible_indices) - 1:
            end_idx = n_letters
        else:
            end_idx = max(prev_idx + 1, min(n_letters - (len(audible_indices) - 1 - k), round(cum_w / total_w * n_letters)))
        sub = letter_spans[prev_idx:end_idx]
        if not sub:
            sub = [letter_spans[min(prev_idx, n_letters - 1)]]
        s_t = sub[0][0]
        e_t = sub[-1][1]
        sc = float(np.mean([x[2] for x in sub]))
        audible_pos_map[char_i] = CharUnit(chars[char_i], "", s_t, e_t, sc)
        prev_idx = end_idx

    last_end = letter_spans[0][0]
    for i, c in enumerate(chars):
        if i in audible_pos_map:
            u = audible_pos_map[i]
            last_end = u.end
            units.append(u)
        else:
            units.append(CharUnit(c, "", last_end, last_end, 1.0))
    return units


def refine_boundaries_with_energy(
    chars: list[CharUnit],
    wav_1d: np.ndarray,
    sr: int,
    win_start: float,
    win_end: float,
) -> list[CharUnit]:
    """Snap trailing/leading silence and ensure monotonic non-overlapping char timings."""
    if not chars:
        return chars

    # Compute 10ms RMS envelope over the line window
    hop = int(sr * 0.01)
    s_idx = max(0, int(win_start * sr))
    e_idx = min(len(wav_1d), int(win_end * sr))
    seg = wav_1d[s_idx:e_idx]
    if len(seg) < hop * 4:
        return chars

    n_frames = len(seg) // hop
    rms = np.sqrt(np.mean(seg[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
    peak = float(np.max(rms)) if len(rms) else 0.0
    if peak > 1e-4:
        thresh = peak * 0.06
        # Extend final audible char end if vocal tail still has energy after CTC end
        last_aud = max((i for i, u in enumerate(chars) if u.end > u.start), default=-1)
        if last_aud >= 0:
            cur_end_frame = min(n_frames - 1, max(0, int((chars[last_aud].end - win_start) / 0.01)))
            ext = cur_end_frame
            while ext + 1 < n_frames and rms[ext + 1] > thresh:
                ext += 1
            new_end = min(win_end, win_start + (ext + 1) * 0.01)
            if new_end > chars[last_aud].end:
                chars[last_aud].end = round(min(new_end, chars[last_aud].end + 0.65), 3)

    # Enforce strict monotonicity and minimum duration for audible chars
    prev_end = chars[0].start
    for u in chars:
        is_punct = u.char in (" ", "　", "…", "・", "、", "。")
        u.start = round(max(prev_end, u.start), 3)
        if is_punct:
            u.end = u.start
        else:
            u.end = round(max(u.start + 0.04, u.end), 3)
        prev_end = u.end
    return chars


def resolve_line_overlaps(lines: list[LineAlignment]) -> list[LineAlignment]:
    """Ensure consecutive lines never overlap so ASS/LRC playback stays clean."""
    for i in range(len(lines) - 1):
        cur, nxt = lines[i], lines[i + 1]
        if cur.end <= nxt.start:
            continue
        limit = round(nxt.start, 3)
        cur.end = limit
        for u in cur.chars:
            if u.start > limit:
                u.start = limit
            if u.end > limit:
                u.end = limit
    return lines


def align_all(vocals_path: Path, ja_path: Path, zh_path: Path, out_dir: Path) -> list[LineAlignment]:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[align] Loading vocals: {vocals_path}")
    waveform, duration = load_wav_16k_mono(vocals_path)
    wav_np = waveform.squeeze(0).numpy()

    print(f"[align] Loading MMS_FA on {device}...")
    bundle = torchaudio.pipelines.MMS_FA
    model = bundle.get_model(with_star=False).to(device)
    model.eval()
    dictionary = bundle.get_dict(star=None)

    cues = load_cues(ja_path, zh_path, duration)
    kks = pykakasi.kakasi()
    results: list[LineAlignment] = []

    for idx, (cue_start, cue_end, ja_text, zh_text) in enumerate(cues, start=1):
        tokens = tokenize_ja_line(ja_text, kks)
        win_start = max(0.0, cue_start - 0.30)
        win_end = min(duration, cue_end + 0.25)

        s_sample = int(win_start * 16000)
        e_sample = int(win_end * 16000)
        seg = waveform[:, s_sample:e_sample].to(device)

        with torch.inference_mode():
            emission, _ = model(seg)
            emission = torch.log_softmax(emission, dim=-1)

        # Frame duration in seconds for this segment
        ratio = seg.shape[1] / emission.shape[1] / 16000.0

        # Build flat character list for MMS_FA
        flat_letters: list[str] = []
        token_slices: list[tuple[str, str, int, int]] = []
        for surf, roma in tokens:
            clean = [ch for ch in roma if ch in dictionary]
            start_l = len(flat_letters)
            flat_letters.extend(clean)
            end_l = len(flat_letters)
            token_slices.append((surf, roma, start_l, end_l))

        targets = torch.tensor([[dictionary[ch] for ch in flat_letters]], dtype=torch.int32, device=device)
        alignments, scores = torchaudio.functional.forced_align(emission, targets, blank=0)
        aligned_tokens = torchaudio.functional.merge_tokens(alignments[0], scores[0].exp())

        # Map each letter in flat_letters to (t_start, t_end, score)
        letter_spans: list[tuple[float, float, float]] = []
        for span in aligned_tokens:
            t0 = win_start + span.start * ratio
            t1 = win_start + span.end * ratio
            letter_spans.append((t0, t1, float(span.score)))

        line_chars: list[CharUnit] = []
        for surf, roma, s_l, e_l in token_slices:
            sub_spans = letter_spans[s_l:e_l]
            units = split_token_to_chars(surf, sub_spans)
            line_chars.extend(units)

        line_chars = refine_boundaries_with_energy(line_chars, wav_np, 16000, win_start, win_end)
        line_start = line_chars[0].start if line_chars else cue_start
        line_end = max((u.end for u in line_chars), default=cue_end)
        roma_line = " ".join(r for _, r in tokens if r)

        results.append(
            LineAlignment(
                index=idx,
                start=round(line_start, 3),
                end=round(line_end, 3),
                ja=ja_text,
                zh=zh_text,
                romaji=roma_line,
                chars=line_chars,
            )
        )
        print(f"  [{idx:02d}/{len(cues)}] {line_start:6.2f} -> {line_end:6.2f} | {ja_text}")

    results = resolve_line_overlaps(results)
    export_outputs(results, out_dir)
    return results


def fmt_lrc_time(sec: float) -> str:
    sec = max(0.0, sec)
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def export_outputs(lines: list[LineAlignment], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Enhanced LRC (Japanese char-by-char)
    elrc_rows = [
        "[ti:鏡面の波 (TSAR Remix)]",
        "[ar:YURiKA / TSAR]",
        "[al:宝石之国]",
        "[by:Gemini MMS_FA + Demucs Forced Aligner]",
        "",
    ]
    for ln in lines:
        parts = [f"[{fmt_lrc_time(ln.start)}]"]
        for u in ln.chars:
            parts.append(f"<{fmt_lrc_time(u.start)}>{u.char}")
        parts.append(f"<{fmt_lrc_time(ln.end)}>")
        elrc_rows.append("".join(parts))
    (out_dir / "518090801.ja.enhanced.lrc").write_text("\n".join(elrc_rows) + "\n", encoding="utf-8")

    # 2. Bilingual ASS with \kf karaoke sweep
    ass_header = """[Script Info]
Title: 鏡面の波 (TSAR Remix) - 逐字卡拉OK字幕
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Serif SC,58,&H00F4FAFF,&H005A7280,&H00121820,&H64000000,-1,0,0,0,100,100,2,0,1,2.5,1.2,2,80,80,96,1
Style: Trans,Noto Sans SC,36,&H00D4E6F1,&H00D4E6F1,&H00121820,&H64000000,0,0,0,0,100,100,1,0,1,2.0,1.0,2,80,80,44,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_events: list[str] = []
    for ln in lines:
        s_str = fmt_ass_time(ln.start)
        e_str = fmt_ass_time(ln.end)
        k_parts: list[str] = []
        cursor = ln.start
        for u in ln.chars:
            gap_cs = max(0, round((u.start - cursor) * 100))
            if gap_cs > 0:
                k_parts.append(f"{{\\k{gap_cs}}}")
            dur_cs = max(1, round((u.end - u.start) * 100)) if u.end > u.start else 0
            if dur_cs > 0:
                k_parts.append(f"{{\\kf{dur_cs}}}{u.char}")
            else:
                k_parts.append(u.char)
            cursor = max(cursor, u.end)
        ass_events.append(f"Dialogue: 0,{s_str},{e_str},Default,,0,0,0,karaoke,{''.join(k_parts)}")
        if ln.zh:
            ass_events.append(f"Dialogue: 0,{s_str},{e_str},Trans,,0,0,0,,{ln.zh}")
    (out_dir / "518090801.bilingual.ass").write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")

    # 3. Structured JSON (for downstream Python/JS PV rendering)
    payload = {
        "title": "鏡面の波 (TSAR Remix)",
        "artists": ["TSAR", "YURiKA"],
        "method": "demucs(htdemucs) + torchaudio MMS_FA + vocal RMS tail refinement",
        "line_count": len(lines),
        "lines": [
            {
                "index": ln.index,
                "start": ln.start,
                "end": ln.end,
                "ja": ln.ja,
                "zh": ln.zh,
                "romaji": ln.romaji,
                "chars": [asdict(c) for c in ln.chars],
            }
            for ln in lines
        ],
    }
    (out_dir / "518090801.karaoke.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[export] Wrote 3 karaoke files to: {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Force-align Japanese lyrics to separated vocals.")
    parser.add_argument("--vocals", type=Path, default=DEFAULT_VOCALS)
    parser.add_argument("--ja-lrc", type=Path, default=DEFAULT_JA_LRC)
    parser.add_argument("--zh-lrc", type=Path, default=DEFAULT_ZH_LRC)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    align_all(args.vocals, args.ja_lrc, args.zh_lrc, args.out_dir)


if __name__ == "__main__":
    main()
