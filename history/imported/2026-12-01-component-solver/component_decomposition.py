"""Exact cube decomposition with explicit remainder digits and clipping."""
from root_domain_check import icbrt


def split(k):
    if k < 1:
        raise ValueError('positive integers required')
    r = icbrt(k)
    c, d = divmod(k-r**3, r*r)
    e, f = divmod(d, r)
    assert 0 <= e < r and 0 <= f < r
    return dict(R=r, C=c, D=d, E=e, F=f)


def reconstruct(v):
    r = v['R']
    return r**3+v['C']*r*r+v['E']*r+v['F']


def chain(k):
    levels = []
    while True:
        v = split(k)
        levels.append(v)
        if v['R'] == 1:
            return levels
        k = v['R']


def intervals(r, lo, hi):
    """Yield valid C,E,F intervals in ascending reconstructed-key order."""
    low, high = max(lo, r**3), min(hi, (r+1)**3-1)
    if low > high:
        return
    for c in range((low-r**3)//(r*r), (high-r**3)//(r*r)+1):
        base = r**3+c*r*r
        dl, dh = max(0, low-base), min(r*r-1, high-base)
        for e in range(dl//r, dh//r+1):
            yield c, e, max(0, dl-e*r), min(r-1, dh-e*r)
