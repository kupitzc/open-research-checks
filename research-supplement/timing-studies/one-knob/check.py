"""Reproduce the numerical examples in One Knob, Three Readings, offline."""

import unittest
from itertools import combinations
from math import exp, isclose, log, sqrt


def amplitude(m, x, u):
    """Normalized axial magnetic field coefficient for TE_(m,0)."""
    return exp(-x * sqrt(4 * m * m - u))


def scan(x0, ratio):
    """Move the observation plane so mode one keeps its nominal amplitude."""
    u = ratio ** 2
    target = amplitude(1, x0, 1)
    x = -log(target) / sqrt(4 - u)
    return x, tuple(amplitude(m, x, u) for m in (1, 2, 3))


def infer(a1, a2):
    """Recover scaled distance and squared frequency ratio in the interior."""
    if not 0 < a2 < a1 < 1:
        raise ValueError("Expected 0 < A2 < A1 < 1")
    first = log(a1) ** 2
    x_squared = (log(a2) ** 2 - first) / 12
    if x_squared <= 0:
        raise ValueError("The readings do not resolve a positive distance")
    u = 4 - first / x_squared
    if not 0 < u < 4:
        raise ValueError("Recovered frequency is outside the model domain")
    return sqrt(x_squared), u


def predict_third(a1, a2):
    """Eliminate both controls from the squared log attenuation law."""
    return exp(-sqrt((8 * log(a2) ** 2 - 5 * log(a1) ** 2) / 3))


def gradient(m, x, u):
    """Central differences of log A with respect to x and u."""
    h = 1e-5
    dx = log(amplitude(m, x + h, u)) - log(amplitude(m, x - h, u))
    du = log(amplitude(m, x, u + h)) - log(amplitude(m, x, u - h))
    return dx / (2 * h), du / (2 * h)


def squarefree_part(n):
    """Remove pairs of equal factors using integer arithmetic."""
    factor = 2
    while factor * factor <= n:
        while n % (factor * factor) == 0:
            n //= factor * factor
        factor += 1
    return n


class WaveguideChecks(unittest.TestCase):
    def close(self, actual, expected, tolerance=1e-11):
        # A fixed absolute tolerance could hide a bad small amplitude.
        self.assertTrue(isclose(actual, expected, rel_tol=tolerance, abs_tol=0),
                        f"{actual!r} differs from {expected!r} by more than "
                        f"{tolerance:g} in relative terms")

    def test_paper_table(self):
        rows = [(1.00, "1.00000", "0.176921", "0.020796", "0.002696"),
                (1.20, "1.08253", "0.176921", "0.016072", "0.001723")]
        for ratio, position, *fields in rows:
            x, readings = scan(1.0, ratio)
            self.assertEqual(f"{x:.5f}", position)
            self.assertEqual([f"{a:.6f}" for a in readings], fields)
        nominal = [amplitude(m, 1, 1) for m in (1, 2, 3)]
        self.assertEqual([f"{a:.8f}" for a in nominal],
                         ["0.17692121", "0.02079623", "0.00269575"])

    def test_lab_grid(self):
        for i in range(10, 181):
            x0 = i / 100
            target = amplitude(1, x0, 1)
            self.close(-log(target) / sqrt(3), x0)
            bets = (target ** sqrt(5), target ** sqrt(35 / 3))
            for j in range(65, 151):
                ratio = j / 100
                with self.subTest(x0=x0, ratio=ratio):
                    x, (a1, a2, a3) = scan(x0, ratio)
                    self.close(a1, target)
                    for actual, bet in zip((a2, a3), bets):
                        if j == 100:
                            self.close(actual, bet)
                        elif j > 100:
                            self.assertLess(actual, bet)
                        else:
                            self.assertGreater(actual, bet)
                    # Both routes to the third reading use only modes 1 and 2.
                    estimated_x, estimated_u = infer(a1, a2)
                    self.close(estimated_x, x)
                    self.close(sqrt(estimated_u), ratio)
                    self.close(amplitude(3, estimated_x, estimated_u), a3)
                    self.close(predict_third(a1, a2), a3)

    def test_rank_interior(self):
        for x in (0.1, 1, 1.8):
            for ratio in (0.65, 1, 1.2, 1.5):
                u = ratio ** 2
                rows = {m: gradient(m, x, u) for m in (1, 2, 3)}
                for m, (dx, du) in rows.items():
                    rate = sqrt(4 * m * m - u)
                    self.close(dx, -rate, 1e-7)
                    self.close(du, x / (2 * rate), 1e-7)
                for i, j in combinations(rows, 2):
                    dx_i, du_i = rows[i]
                    dx_j, du_j = rows[j]
                    determinant = dx_i * du_j - du_i * dx_j
                    self.assertGreater(determinant, 0)
                    li, lj = sqrt(4 * i * i - u), sqrt(4 * j * j - u)
                    self.close(determinant, x * (lj * lj - li * li) /
                               (2 * li * lj), 1e-7)

    def test_entrance_and_incompatible_readings(self):
        for u in (0.25, 1, 1.44, 3.5):
            for m in (1, 2, 3):
                self.assertEqual(amplitude(m, 0, u), 1)
        for pair in ((1, 1), (0.5, 0.6), (0.5, 0.4), (0.5, 0)):
            with self.assertRaises(ValueError):
                infer(*pair)

    def test_prime_selection(self):
        primes = (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
        seen = set()
        for p in primes:
            m = (p - 1) // 2
            n = 4 * m * m - 1
            self.assertEqual(n, p * (p - 2))
            self.assertNotEqual(n % (p * p), 0)
            part = squarefree_part(n)
            self.assertEqual(part % p, 0)
            self.assertTrue(all(earlier % p for earlier in seen))
            self.assertNotIn(part, seen)
            seen.add(part)
        self.assertEqual(squarefree_part(11 * 9), 11)

    def test_mode_thirteen(self):
        self.assertEqual(4 * 13 ** 2 - 1, 15 ** 2 * 3)
        self.assertEqual(squarefree_part(675), squarefree_part(3))
        for i in range(181):
            x = i / 100
            self.close(amplitude(13, x, 1), amplitude(1, x, 1) ** 15)


if __name__ == "__main__":
    print(" f/f0        x           A1          A2          A3")
    for frequency_ratio in (1.00, 1.20):
        distance, fields = scan(1, frequency_ratio)
        print(f" {frequency_ratio:.2f}   {distance:.5f}   " +
              "  ".join(f"{a:.8f}" for a in fields), flush=True)
    unittest.main(verbosity=2)
