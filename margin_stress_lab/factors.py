from math import ceil, exp, sqrt
from random import Random

from .engine import money
from .pricing import mark, number


def generate(model, seed):
    rng = Random(seed)
    for _ in range(model["days"]):
        shock = {}
        common = rng.gauss(0, 1)
        for factor in model["factors"]:
            field = factor["field"]
            weight = number(factor["loading"])
            if abs(weight) > 1:
                raise ValueError("loading must be inside [-1,1]")
            sigma = number(factor["daily_sigma"], 0)
            z = weight * common + sqrt(1 - weight ** 2) * rng.gauss(0, 1)
            move = sigma * z if field == "vol" else exp(sigma * z - sigma ** 2 / 2) - 1
            group = shock.setdefault(field, {})
            if factor["key"] in group:
                raise ValueError("duplicate risk factor")
            group[factor["key"]] = move
        yield shock


def reprice(positions, shock):
    result = []
    for p in positions:
        key = p["underlying"]
        forward = p["forward"] * (1 + shock.get("price", {}).get(key, 0))
        updated = dict(p, forward=forward)
        if p["kind"] != "future":
            if p["days"] <= 0:
                raise ValueError("path extends beyond expiry")
            updated["days"] = p["days"] - 1
            updated["vol"] = max(0, p["vol"] + shock.get("vol", {}).get(key, 0))
        result.append(updated)
    return result


def sensitivities(positions):
    rows = []
    for p in positions:
        factor = p["qty"] * p["multiplier"]
        h = p["forward"] * 0.001
        up = mark(dict(p, forward=p["forward"] + h), ())
        down = mark(dict(p, forward=p["forward"] - h), ())
        mid = mark(p, ())
        vol = mark(p, ({"vol": {p["underlying"]: 0.01}},))
        next_price = mark(dict(p, days=max(0, p.get("days", 0) - 1)), ())
        rows.append(dict(id=p["id"], account=p["account"],
                         delta=round(factor * (up - down) / (2 * h), 6),
                         gamma=round(factor * (up + down - 2 * mid) / h ** 2, 6),
                         vega_1pp=round(factor * (vol - mid), 6),
                         theta_day=round(factor * (next_price - mid), 6)))
    return rows


def tail(losses, level):
    if not 0 < level < 1 or not losses:
        raise ValueError("invalid confidence or empty sample")
    ordered = sorted(losses, reverse=True)
    mass = round(len(losses) * (1 - level), 10)
    if not mass:
        raise ValueError("tail too small")
    whole = int(mass)
    total = sum(ordered[:whole])
    if whole < len(ordered):
        total += (mass - whole) * ordered[whole]
    return dict(var=money(ordered[len(ordered) - ceil(len(ordered) * level)]),
                expected_shortfall=money(total / mass))
