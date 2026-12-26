"""Zero-drift reference in the same coordinates used for the barrier."""
from functools import lru_cache
from math import exp, pi, sqrt
import numpy as np
from scipy.special import ndtr, roots_legendre

HORIZONS = (5, 10, 21, 63)
STRIKES = (.5, 1., 1.5, 2., 3.)
WIDTHS = (1., 1.5, 2.)
SIDES = (("up", 1.), ("down", -1.))


def touch(k, drift=0.):
    """Signed total drift in ex ante horizon SDs. Unit terminal variance."""
    return ndtr(drift - k) + np.exp(2 * k * drift) * ndtr(-drift - k)


def density(k):
    return exp(-.5 * k * k) / sqrt(2 * pi)


def corridor(k):
    """Symmetric two absorbing walls, evaluated at the midpoint."""
    return sum(4 / (pi * j) * (-1) ** ((j - 1) // 2) *
               exp(-.125 * (pi * j / k) ** 2) for j in range(1, 64, 2))


@lru_cache(None)
def grid_mass(k, n, both=False, precision=1.):
    """Exact Gaussian walk recursion up to quadrature and a 10-sigma tail.

    Use a composite Gauss rule and a sparse kernel where the monitoring
    grid is fine. Propagate the mass strictly inside the walls at each fix.
    """
    from scipy.sparse import csr_matrix
    if k <= 0 or n < 1:
        raise ValueError("Positive distance and observation count required")
    a = -k if both else -10.
    width = (k - a) * sqrt(n)
    # Each 12-node panel spans at most four step SDs.
    pieces = max(1, int(np.ceil(precision * width / 4)))
    z, w = roots_legendre(12)
    step = (k - a) / pieces
    x = a + step * (np.arange(pieces)[:, None] + .5 * (1 + z)).ravel()
    w = np.tile(.5 * step * w, pieces) * sqrt(n / (2 * pi))
    mass = w * np.exp(-.5 * n * x ** 2)
    if n > 1:
        dx = x[:, None] - x[None, :]
        mat = np.exp(-.5 * n * dx ** 2) * w[:, None]
        mat[np.abs(dx) > 10 / sqrt(n)] = 0.
        if len(x) > 150:
            mat = csr_matrix(mat)
        for _ in range(n - 1):
            mass = mat @ mass
    return x, mass


@lru_cache(None)
def grid(k, n, both=False, precision=1.):
    _, mass = grid_mass(k, n, both, precision)
    return float(mass.sum() if both else 1 - mass.sum())


def sampled_touch(k, h, drift=0.):
    """Terminal exponential tilt of the killed zero-drift density."""
    d = np.asarray(drift)
    if d.ndim == 0 and d == 0:
        return grid(k, h)
    x, mass = grid_mass(k, h)
    return 1 - np.exp(d[..., None] * x - .5*d[..., None]**2) @ mass


@lru_cache(None)
def estimation_null(k, lookback):
    """Ex ante continuous-wall hit when the historical SD is itself random.

    Gaussian iid increments, true scale fixed. The independent future
    maximum divided by a prior sample SD is absolute Student, not normal.
    This does not correct conditional states, volatility changes or floors.
    """
    from scipy.special import stdtr
    return 2 * stdtr(lookback - 1, -k)
