"""Check exact readout identities and noiseless fingerprints before blind scoring."""

import csv
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys


def features(stamps):
    a,b,c,d = stamps
    first, second = (c-b)/(b-a), (d-c)/(c-b)
    cross = (c-a)*(d-b)/((c-b)*(d-a))
    return first, second, cross


def check(training):
    for gaps in ((2,3,5),(1,1,1),(4,2,1),(2,-1,3)):
        a = Fraction(0)
        b = a + gaps[0]
        c = b + gaps[1]
        d = c + gaps[2]
        first, second, cross = features((a,b,c,d))
        assert cross == (1+first)*(1+second)/(1+first+first*second)
    counts = Counter()
    with training.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if float(row["sigma"]) != 0:
                continue
            first, second, cross = features([float(row[k]) for k in "abcd"])
            label = row["label"]
            if label == "coast":
                assert max(abs(x-1) for x in (first, second)) < 1e-10
            elif label == "exp":
                assert abs(first-second) < 1e-10 and 0 < first < 1 and cross < 4/3
            elif label == "accel":
                assert 0 < first < second < 1
            else:
                raise ValueError(label)
            if label != "exp":
                assert abs(cross - 4/3) < 1e-10
            counts[label] += 1
    assert counts == {"coast": 1800, "exp": 1800, "accel": 1800}
    print("Exact gap identity and all 5400 noiseless training controls passed.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
