"""Export two plain, line-timed SRT tracks from the same millisecond clock as the PV."""
import argparse
from pathlib import Path

from v2.timeline import MASTER, Timeline

OUT = MASTER.parents[1] / 'srt'
PREFIX = '518090801.'


def timestamp(ms):
    seconds, fraction = divmod(ms, 1000)
    minutes, ss = divmod(seconds, 60)
    hh, mm = divmod(minutes, 60)
    return f'{hh:02}:{mm:02}:{ss:02},{fraction:03}'


def tracks(rows):
    zh, ja_ro = [], []
    for row in rows:
        units = row['units']
        suffix = row['suffix']
        chinese = ''.join(row['zh']) + suffix
        japanese = ''.join(u['ja'] for u in units) + suffix
        romaji = ''.join((' ' if u['space'] else '') + u['roma'] for u in units).strip()
        if any(not s or '\n' in s or '\r' in s for s in (chinese, japanese, romaji)):
            raise ValueError(f'Empty or multiline verse in source row {row["id"]}')
        # End at the last sung unit, not the following line's start; leave instrumental gaps clear.
        head = f'{row["id"]}\n{timestamp(row["start"])} --> {timestamp(row["end"])}\n'
        zh.append(head + chinese)
        ja_ro.append(head + japanese + '\n' + romaji)
    return {PREFIX+'zh-Hans.srt': '\n\n'.join(zh)+'\n',
            PREFIX+'ja-romaji.srt': '\n\n'.join(ja_ro)+'\n'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='verify both outputs byte for byte, without writing')
    parser.add_argument('--output-dir',type=Path,default=OUT)
    args = parser.parse_args()
    rows = Timeline().rows
    if not args.check:args.output_dir.mkdir(parents=True,exist_ok=True)
    for name,text in tracks(rows).items():
        path = args.output_dir/name
        data = text.encode('utf-8')  # BOM-free; LF matches the repository's .gitattributes
        if not path.is_file() or path.read_bytes()!=data:
            if args.check:parser.exit(1,f'Missing or outdated subtitle: {path}\n')
            path.write_bytes(data)
        print(f'{name}: {len(rows)} cues | {timestamp(rows[0]["start"])} – {timestamp(rows[-1]["end"])}')


if __name__=='__main__':main()
