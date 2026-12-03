import numpy as np
import pytest

from printing_pipeline.virtual_axis import convert


def test_timing_direction_change_travel_and_dwell():
    result = convert([0, .5, 1.5, 1.75, 2], [[0,0,0], [1,0,0], [-1,0,0], [-1,0,1], [-1,0,1]],
                     ["travel", "raster", "circle", "lift", "stop"], ratio=.25)
    commands = [s.split(" ;")[0] for s in result.splitlines() if "t_end_s" in s]
    assert commands == ["G1 X1.000000000 E0.250000000 F120.000000000",
                        "G1 X3.000000000 E0.500000000 F120.000000000",
                        "G1 X4.000000000 E0.000000000 F240.000000000", "G4 P250.000000000"]
    assert result.endswith("M400\n")


def test_acceleration_reference_changes_feed_and_preserves_relative_e_sum():
    xyz = [[0,0,0], [1,0,0], [3,0,0], [4,0,0]]
    lines = convert([0,1,2,3], xyz, ["perimeter"]*4, ratio=1/3).splitlines()
    moves = [line.split() for line in lines if line.startswith("G1 ")]
    assert [float(m[3][1:]) for m in moves] == [60,120,60]
    assert sum(float(m[2][1:]) for m in moves) == pytest.approx(4/3, abs=1e-9)


@pytest.mark.parametrize("times, mode", [([0,0], "raster"), ([0,np.nan], "travel"),
                                         ([0,1], "stop"), ([0,1], "unknown")])
def test_reject_ambiguous_intervals(times, mode):
    with pytest.raises(ValueError):
        convert(times, [[0,0,0],[1,0,0]], ["travel",mode])
