"""Static publication jacket. The music video itself never switches clocks or uses this lettering."""
from io import BytesIO
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw

from shared.type_atlas import tracked
from . import wave

POSE = 7.4                  # keep the approved teal water, hero and its reflection
PEAK_FRAME = 3326           # first Drop, 01:50.867; two distinct crests with a valley between
SIZE = (1920,1080)


class JacketSky:
    @staticmethod
    def paint(program,sound,letters,t,shot,pic,palette,bright,size):
        wave.paint(program,sound,letters,t,shot,pic,palette,bright,size)
        program['bands'].write(sound.sky_bands[PEAK_FRAME].tobytes())
        program['motion'].value=(151.,.95)
        # The poster has no in-film HUD. Its copy is laid out clear of the sky and stones.
        for key in ('textBox','extraBox','hudLeft','hudRight'):program[key].value=wave.EMPTY


def art(film):
    image=film.image(POSE,sky=JacketSky,show_type=False)
    if image.size!=SIZE:raise ValueError('the native type plate is 1920x1080')
    pen=ImageDraw.Draw(image)
    def label(s,face,size,weight,tracking,x,y,colour):
        im=tracked(s,face,size,tracking,weight);mask=im.crop(im.getbbox())
        image.paste(colour,(x,y,x+mask.width,y+mask.height),mask)
        return mask.width

    # All essential copy survives a centred 4:3 crop (x=240..1680) as well as the wide cover.
    ivory='#F7F4E9'; mist='#D4E5E4'; gold='#FFE19C'
    pen.rectangle((285,458,345,462),fill=gold)
    label('宝石之国  /  OP','jp',51,600,2,366,435,mist)
    label('鏡面の波','jp',212,650,4,284,546,ivory)
    label('Kyōmen no Nami','italic',62,530,1,290,772,ivory)
    label('YURiKA   /   TSAR REMIX','caps',44,530,1.8,290,869,gold)

    # Keep the publication mark outside the primary title stack; no decorative micro-copy in the sky.
    label('折光体','jp',35,550,5,285,84,mist)
    label('/   AFTERIMAGE III','caps',27,530,2.3,428,92,mist)
    return image


def save(film,path,scratch):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    out=BytesIO();art(film).save(out,'JPEG',quality=95,subsampling=0,optimize=True)
    out.seek(0)
    with Image.open(out) as check:
        check.load()
        if check.size!=SIZE or check.format!='JPEG':raise ValueError('invalid cover')
    # Keep any old cover until the complete new JPEG is encoded. No video encoder is involved.
    scratch=Path(scratch);scratch.mkdir(parents=True,exist_ok=True)
    if os.stat(scratch).st_dev==os.stat(path.parent).st_dev:
        with tempfile.TemporaryDirectory(dir=scratch,prefix='cover-') as tmp:
            stage=Path(tmp)/'cover.jpg';stage.write_bytes(out.getvalue());os.replace(stage,path)
    else:path.write_bytes(out.getvalue())
    print(f'Saved {path} | {SIZE[0]}x{SIZE[1]} JPEG',flush=True)
