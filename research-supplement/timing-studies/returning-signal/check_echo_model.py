"""Ray timing and equal-gap checks for the echo model. Run with Python 3."""
from math import exp, expm1, hypot, isclose, log, sqrt


def bisect(f, left, right):
    assert f(left) <= 0 <= f(right)
    for _ in range(80):
        middle = (left + right) / 2
        if f(middle) < 0:
            left = middle
        else:
            right = middle
    return (left + right) / 2


def emission_time(arrival, position):
    # c = 1. On the inbound leg a ray at position y has t_arrival = s + y.
    scatter = bisect(lambda s: s + position(s) - arrival, 0, arrival)
    return scatter - position(scatter)


def equal_gap_time(p, scale):
    def earlier_minus_later(t):
        return (p(t / 2) - p(t / 4)) - (p(t) - p(t / 2))
    return bisect(earlier_minus_later, 0.1 * scale, 4 * scale)


def close(actual, expected):
    assert isclose(actual, expected, rel_tol=2e-11, abs_tol=2e-13), (actual, expected)


def main():
    phi = (1 + sqrt(5)) / 2
    worst = 0.0
    for scale in (0.25, 1.0, 7.0):
        # Uniform proper acceleration from rest. Rationalized to avoid cancellation.
        def position(s):
            return s*s / (hypot(scale, s) + scale)

        def rational(t):
            return emission_time(t, position)

        def exponential(t):
            return -scale * expm1(-t/scale)

        for i in range(1, 151):
            t = scale * i / 10
            error = abs(rational(t) - scale*t/(scale+t)) / scale
            worst = max(worst, error)
            close(rational(t), scale*t/(scale+t))
            for beta in (0.1, 1/3, 0.8):
                close(emission_time(t, lambda s: beta*s), t*(1-beta)/(1+beta))

        for p, fraction, crossover in ((rational, 2/3, 2), (exponential, 1/phi, 4*log(phi))):
            t = equal_gap_time(p, scale)
            close(t/scale, crossover)
            close(1 - p(t/4)/scale, fraction)

        # Predict successive timestamp gaps without fitting an endpoint.
        h = scale/4
        for start in (0, scale, 2*scale):
            for p, expected in ((exponential, exp(-h/scale)),
                                (rational, (scale+start)/(scale+start+2*h))):
                ratio = (p(start+2*h)-p(start+h))/(p(start+h)-p(start))
                close(ratio, expected)

    print("Ray intersections, both equal-gap crossings and spacing-ratio controls passed.")
    print(f"Largest error in the uniformly accelerated timing map, in units of T: {worst:.3g}")
    print(f"Quarter-time remaining fractions: exponential {1/phi:.9f}, rational {2/3:.9f}")


if __name__ == "__main__":
    main()
