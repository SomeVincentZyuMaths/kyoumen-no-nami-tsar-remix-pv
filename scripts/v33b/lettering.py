"""Set larger native glyphs, not a zoom of the video or of the finished text plates."""
from functools import lru_cache
from shared.score import CHAPTERS
from v32.lettering import LettersV32


class LargerType:
    lyric_faces = (92, 79, 40, 37, 53)
    lyric_grid = (195, 142, 153, 12, 308, 399)
    lyric_width, lyric_sheet = 812, (864, 453)
    wrapped_slack = 16  # line 34 measures 822 px; keep its Japanese face at native size on two rails
    credit_column = 368
    header_shift = (-24, -40)

    def lyric_origin(self, shot, rails):
        return (1010 if shot.words == 'right' else 132, 330 if rails == 1 else 273)

    @staticmethod
    def point_size(f,size):
        # English labels/folio and credit copy need a little more help than the display face.
        scale = 1.22 if f in ('caps','cn','folio','mono','italic') or size <= 35 else 1.15
        return round(size*scale)

    def text(self, s, f, size, x, y, color, k=0, w=530, a=1., wipe=1., align='left'):
        return super().text(s,f,self.point_size(f,size),x,y,color,k,w,a,wipe,align)

    @lru_cache(maxsize=24)
    def headers(self,chapter,edge):
        hx,hy=self.header_shift
        _,wl,hl=self.mask('REFRACTION STUDIES  /  '+self.imprint,'caps',self.point_size('caps',19),3.,530)
        _,wr,hr=self.mask('   /   '.join(CHAPTERS[chapter][:2]),'caps',self.point_size('caps',18),2.3,530)
        return ((97+hx-7,68+hy-7,158+hx+wl+7,max(105,75+hl)+hy+7),
                (edge-wr-7,76+hy-7,edge+7,76+hy+hr+7))


class LettersV33b(LargerType, LettersV32):
    pass
