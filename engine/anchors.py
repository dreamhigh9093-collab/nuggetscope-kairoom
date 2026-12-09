"""Time anchors shared by scene.py (Blender), subs.py and validate.py.

An anchor says WHEN something happens inside a line, tied to the voice:
  "w:gravity"      start of the word "gravity" in this line (lowercase, letters/digits only: "you're" -> "w:youre")
  "w:the#2"        the 2nd "the" in this line
  "w:gravity+0.2"  0.2 s after that word starts ("-0.1" works too)
  "L" / "L+0.5"    start of this line's voice
  "e" / "e-0.3"    end of this line's voice
  "cut"            start of this line's shot (the cut, a little before the voice)
  1.5              a number = seconds after the line's voice starts
"""
import re

RX = re.compile(r"^(?:w:([a-z0-9]+)(?:#(\d+))?|(L|e|cut))([+-]\d*\.?\d+)?$")


def norm(w):
    return ''.join(c for c in str(w).lower() if c.isalnum())


class Timeline:
    def __init__(self, lines_json, words):
        self.LN = lines_json['lines']; self.DUR = lines_json['duration']; self.WD = words
        n = len(self.LN)
        self.CUT = [0.0] + [(self.LN[i - 1]['end'] + self.LN[i]['start']) / 2 for i in range(1, n)] + [self.DUR + 1]

    def word(self, word, li, nth=1):
        k = 0
        for w in self.WD:
            if w['line'] == li and norm(w['w']) == word:
                k += 1
                if k == nth: return w['s']
        raise KeyError(f'line {li + 1}: word "{word}"' + (f' #{nth}' if nth > 1 else '') + ' not in the spoken text')

    def at(self, a, li, default='L'):
        if a is None: a = default
        if isinstance(a, (int, float)): return self.LN[li]['start'] + float(a)
        m = RX.match(str(a).strip())
        if not m: raise ValueError(f'line {li + 1}: bad anchor "{a}"')
        w, nth, base, off = m.groups()
        if w: t = self.word(w, li, int(nth or 1))
        elif base == 'L': t = self.LN[li]['start']
        elif base == 'e': t = self.LN[li]['end']
        else: t = self.CUT[li]
        return t + float(off or 0)

    def shot_of(self, t):
        for i in range(len(self.CUT) - 1):
            if self.CUT[i] <= t < self.CUT[i + 1]: return i
        return len(self.LN) - 1
