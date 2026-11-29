"""Asked colour vs semantic-map track (gurdy_core/vision/color_match.py, INC-20261129-05)."""
from gurdy_core.vision.color_match import best_color_matches, color_match


def test_exact_and_no_colour():
    assert color_match("orange", "orange") == 2 and color_match("", "brown") == 2 and color_match("red", "blue") == 0


def test_brown_cone_with_orange_votes_is_an_orange_cone():
    # retest_1129 mini_cone_3: 17 of 20 sightings 'brown', 3 'orange'
    assert color_match("orange", "brown", {"brown": 17, "orange": 3}, "mini_cone") == 1


def test_confusion_needs_own_votes_and_is_one_way_and_per_class():
    assert color_match("orange", "brown", {"brown": 17, "orange": 2}, "mini_cone") == 1      # retest_1129b_r1: 2 votes are enough
    assert color_match("orange", "brown", {"brown": 20, "orange": 1}, "mini_cone") == 0      # a single orange reading is not
    assert color_match("orange", "brown", None, "mini_cone") == 0                             # no votes known
    assert color_match("brown", "orange", {"orange": 17, "brown": 3}, "mini_cone") == 0      # asking 'brown' stays exact
    assert color_match("orange", "brown", {"brown": 41, "orange": 7}, "mini_toolbox") == 0   # smoke_1128b: cone mis-classed
    assert color_match("gray", "white", {"white": 10, "gray": 9}, "traffic_cone") == 0        # no plain vote-share rule


class T:
    def __init__(self, cls, color, colors=None):
        self.cls, self.color, self.colors = cls, color, colors or {}


def test_an_exact_match_beats_a_confused_one():
    exact, confused = T("mini_cone", "orange"), T("mini_cone", "brown", {"brown": 9, "orange": 4})
    got = best_color_matches("orange", [confused, exact], lambda t: t.color, lambda t: t.colors, lambda t: t.cls)
    assert got == [exact]
    got = best_color_matches("orange", [confused], lambda t: t.color, lambda t: t.colors, lambda t: t.cls)
    assert got == [confused]
