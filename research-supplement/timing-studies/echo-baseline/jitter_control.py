"""Post-score algebra control. Move the same jitter upstream of the two maps."""

from fractions import Fraction as F
from random import Random

from algebra import features


def main():
    rng = Random(36004)
    for _ in range(1000):
        # Four identically perturbed reception instants, fed to both laws.
        h = F(rng.randint(10,100),100)
        start = F(rng.randint(1,100),100)
        scale = F(rng.randint(70,140),100)
        t = [start + i*h + F(rng.randint(-40,40),1000) for i in range(4)]
        coast = [F(5,3) + F(3,5)*v for v in t]
        accel = [F(1,7) + F(8,7)*v/(1+v/scale) for v in t]
        assert features(coast)[2] == features(accel)[2] == features(t)[2]
    print("1000 exact shared upstream-jitter controls passed.")


if __name__ == "__main__":
    main()
