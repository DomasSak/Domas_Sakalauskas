"""Small checks that the maths functions give known answers."""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent / "src"))   # lets Python find stats.py in src/
from stats import share_with_error, straight_line


def test_share_with_error():
    share, error = share_with_error(25, 100)
    assert share == 0.25
    assert abs(error - 0.0433) < 0.0001      # sqrt(0.25 * 0.75 / 100) = 0.0433


def test_straight_line():
    assert straight_line(2019, 100, -5) == 100
    assert straight_line(2021, 100, -5) == 90