import json
from math import exp, sqrt, log, erfc, ceil

from .pricing import black76, number, positive


def implied(kind, forward, strike, days, premium, tol=1e-10):
    positive(days)
    positive(tol)
    intrinsic = black76(kind, forward, strike, 0, days)
    upper = forward if kind == "call" else strike
    if not intrinsic <= number(premium) < upper:
        raise ValueError("premium outside bounds")
    if premium == intrinsic:
        return 0.0
    lo, hi = 0.0, 1.0
    while black76(kind, forward, strike, hi, days) < premium:
        hi *= 2
        if hi > 128:
            raise ValueError("volatility cannot be bracketed")
    for _ in range(100):
        mid = (lo + hi) / 2
        price = black76(kind, forward, strike, mid, days)
        if abs(price - premium) <= tol:
            return mid
        if price < premium:
            lo = mid
        else:
            hi = mid
    raise ValueError("implied volatility did not converge")


def tree(kind, forward, strike, vol, days, steps):
    if type(steps) is not int or steps < 1:
        raise ValueError("positive steps required")
    sign = {"call": 1, "put": -1}[kind]
    positive(forward)
    positive(strike)
    width = number(vol, 0) * sqrt(number(days, 0) / (365 * steps))
    if width == 0:
        return max(0, sign * (forward - strike))
    prob = 1 / (1 + exp(width))
    values = [max(0, sign * (forward * exp((2 * i - steps) * width) - strike))
              for i in range(steps + 1)]
    for n in range(steps, 0, -1):
        for i in range(n):
            values[i] += prob * (values[i+1] - values[i])
    return values[0]


def coverage(returns, window=250, alpha=0.05):
    if not 0 < alpha < 1 or not 1 < window < len(returns):
        raise ValueError("invalid backtest window")
    losses = [-number(x) for x in returns]
    index = max(0, ceil((1 - alpha) * window) - 1)
    hits = []
    for t in range(window, len(losses)):
        threshold = sorted(losses[t-window:t])[index]
        hits.append(int(losses[t] > threshold))
    total, count = len(hits), sum(hits)
    rate = count / total
    stat = 0
    for n, fitted, null in [(count, rate, alpha), (total-count, 1-rate, 1-alpha)]:
        if n:
            stat += 2 * n * log(fitted / null)
    return dict(days=total, exceptions=count, fraction=rate, expected=alpha,
                kupiec_lr=stat, p_value=erfc(sqrt(max(0, stat) / 2)))


def verify():
    rows = []
    for kind in ("call", "put"):
        for strike in (90, 100, 110):
            price = black76(kind, 100, strike, 0.32, 90)
            vol = implied(kind, 100, strike, 90, price)
            errors = {n: abs(tree(kind, 100, strike, 0.32, 90, n) - price)
                      for n in (32, 128, 512)}
            rows.append(dict(kind=kind, strike=strike, black76=price, iv=vol, errors=errors))
    return rows


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", type=Path)
    args = parser.parse_args()
    result = {"options": verify()}
    if args.study:
        data = json.loads(args.study.read_bytes())
        result["var"] = {k: coverage(v["daily"]) for k, v in data["portfolio"].items()}
    print(json.dumps(result, indent=2))
