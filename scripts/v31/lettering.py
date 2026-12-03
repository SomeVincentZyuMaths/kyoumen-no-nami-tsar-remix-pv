from shared.score import ease
from v3.lettering import LettersV3
from .edit import cut_at

class Opening:
    def opening_alpha(self,t):return 1.-ease(10.75,12.14,t)

    def draw(self,t,shot,total):
        # No quoted lyrics, titles, credits, HUD or V3's fade from black in the cold open.
        if cut_at(t) is None:super().draw(t,shot,total)

class LettersV31(Opening,LettersV3):pass
