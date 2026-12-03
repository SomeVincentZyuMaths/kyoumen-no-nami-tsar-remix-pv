# 逐字歌词生成流水线 (`scripts/逐字歌词bygemini`)

基于 **Demucs 人声分离** + **MMS_FA 声学强制对齐** + **人声能量包络校准**，为 `鏡面の波 (TSAR Remix)` 生成日文逐字（汉字/假名级）卡拉OK歌词。

## 目录结构

- `separate_vocals.py`：调用 Demucs (`htdemucs`) 分离原曲人声至临时目录（默认 `D:\temp\gemini\tsar-lyric-align\demucs`）。
- `align_lyrics.py`：使用 `pykakasi` + 歌词读音校正表将日文分词转为音素序列，结合原 LRC 句级窗口，通过 `torchaudio.pipelines.MMS_FA` 对齐每个字的时间戳并做人声尾音包络与零重叠修整。
- `run.py`：一键串行执行人声分离（已分离时自动复用缓存）与逐字对齐导出。
- `verify_lyrics.py`：校验输出文件完整性、时间戳单调性及零重叠。

## 运行方式

在仓库根目录或任意目录执行：

```powershell
uv run --python 3.12 --project "scripts/逐字歌词bygemini" python "scripts/逐字歌词bygemini/run.py"
uv run --python 3.12 --project "scripts/逐字歌词bygemini" python "scripts/逐字歌词bygemini/verify_lyrics.py"
```

## 输出文件（位于 `lyric/逐字bygemini/`）

1. `518090801.ja.enhanced.lrc`：Enhanced LRC 逐字歌词（`<mm:ss.xx>` 时间标签）。
2. `518090801.bilingual.ass`：ASS 双语卡拉OK字幕（`\kf` 渐进扫色 + 中文翻译）。
3. `518090801.karaoke.json`：结构化 JSON（包含句、单字级 `start`/`end`/`score`）。
