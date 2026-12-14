from math import isfinite, log, sqrt
from statistics import NormalDist


cdf = NormalDist().cdf


def number(x, minimum=None):
    if type(x) not in (float, int) or not isfinite(x):
        raise ValueError(f"invalid number: {x}")
    if minimum is not None and x < minimum:
        raise ValueError(f"{x} below {minimum}")
    return x


def positive(x):
    if number(x) <= 0:
        raise ValueError("expected positive value")
    return x


def black76(kind, forward, strike, vol, days):
    positive(forward)
    positive(strike)
    sign = {"call": 1, "put": -1}[kind]
    width = number(vol, 0) * sqrt(number(days, 0) / 365)
    if not width:
        return max(sign * (forward - strike), 0)
    d1 = log(forward / strike) / width + width / 2
    d2 = d1 - width
    return sign * (forward * cdf(sign * d1) - strike * cdf(sign * d2))


def mark(position, shocks):
    symbol = position["underlying"]
    forward = positive(position["forward"])
    vol = number(position.get("vol", 0), 0)
    for shock in shocks:
        forward *= positive(1 + shock.get("price", {}).get(symbol, 0))
        vol = max(0, vol + shock.get("vol", {}).get(symbol, 0))
    if position["kind"] == "future":
        return forward
    if "vol" not in position:
        raise ValueError("option requires vol")
    return black76(position["kind"], forward, position["strike"], vol, position["days"])
