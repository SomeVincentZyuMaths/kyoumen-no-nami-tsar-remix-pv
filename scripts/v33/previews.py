"""The only V3.3 delivery: see the requested vocal shot first, then hear the unbroken Drop."""
from shared.score import AUDIO, FPS

NAME = '01_天空圆盘频谱_人声与Drop_28s.mp4'
SPANS = (range(140*FPS, 147*FPS), range(104*FPS, 125*FPS))
CLOCK = (*SPANS[0], *SPANS[1])


def track():
    # Trim the source PCM by sample, not a seek into the MP3. One final AAC encode;
    # 5 ms edge ramps remove edit clicks without a silent spacer or a displaced beat.
    step, ramp = 44100 // FPS, 220
    graph = ['[1:a:0]asplit=2[a0][a1]']
    for i, span in enumerate(SPANS):
        graph.append(f'[a{i}]atrim=start_sample={span.start*step}:end_sample={span.stop*step},'
                     f'asetpts=PTS-STARTPTS,afade=t=in:ss=0:ns={ramp},'
                     f'afade=t=out:ss={len(span)*step-ramp}:ns={ramp}[s{i}]')
    graph.append('[s0][s1]concat=n=2:v=0:a=1[music]')
    return ['-i', str(AUDIO), '-filter_complex', ';'.join(graph), '-map', '0:v:0', '-map', '[music]']
