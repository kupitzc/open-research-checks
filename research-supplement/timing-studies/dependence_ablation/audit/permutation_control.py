"""No-outcome analytic control over all four-slot derangements."""
from fractions import Fraction as F
from itertools import permutations
from statistics import mean

x=tuple(map(F,(1,9,2,5)))
y=tuple(map(F,(4,20,11,7)))
derangements=[p for p in permutations(range(4)) if all(i!=j for i,j in enumerate(p))]
def product(p):return mean(F(x[i]*y[j]) for i,j in enumerate(p))
def covariance(p):
    return sum((x[i]-mean(x))*(y[j]-mean(y)) for i,j in enumerate(p))/3
distinct=mean(F(x[i]*y[j]) for i in range(4) for j in range(4) if i!=j)
intact=product(range(4))
assert len(derangements)==9
assert all(sorted(y[j] for j in p)==sorted(y) for p in derangements)
assert mean(product(p) for p in derangements)==distinct
assert intact-distinct==covariance(range(4))
assert mean(covariance(p) for p in derangements)==-covariance(range(4))/3
assert any(covariance(p) for p in derangements)
print("All nine derangements preserve marginals. Their mean cross-product equals the all-distinct mean; their mean sample-centered covariance is -1/3 of the intact covariance.")
