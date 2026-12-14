from statistics import mean

from .engine import account_report, money, run, validate_grid, values
from .factors import generate, reprice, sensitivities, tail
from .treasury import cents, Treasury


def market_path(data, shocks):
    accounts = data["accounts"]
    positions = data["positions"]
    initial = values(positions)
    symbols = {p["underlying"] for p in positions}
    currencies = {a["currency"] for a in accounts.values()} - {data["base_currency"]}
    rates = {k: a["fx"] for k, a in accounts.items()}
    for day, shock in enumerate(shocks, 1):
        validate_grid({"step": shock}, symbols, currencies, True)
        positions = reprice(positions, shock)
        current = values(positions)
        free = {}
        pnl = 0
        detail = {}
        for key, account in accounts.items():
            rates[key] *= 1 + shock.get("fx", {}).get(account["currency"], 0)
            group = [p for p in positions if p["account"] == key]
            gain = sum(current[p["id"]] - initial[p["id"]] for p in group)
            equity = account["equity"] + gain
            pnl += equity * rates[key] - account["equity"] * account["fx"]
            risk, *_ = account_report(dict(account, equity=equity), group, {}, data["scans"])
            free[key] = cents(equity) - cents(risk["required"])
            detail[key] = dict(equity=money(equity), required=risk["required"],
                               scan=risk["binding_scan"], fx=round(rates[key], 6))
        yield dict(day=day, free=free, fx=rates.copy(), pnl=pnl, accounts=detail, shock=shock)


def evaluate(data, market, routes):
    bank = Treasury(data["accounts"], routes, data["reserve"])
    records = []
    for row in market:
        day, fx = row["day"], row["fx"]
        free = bank.allocate(day, row["free"])
        gap = sum(max(0, -v) * fx[k] / 100 for k, v in free.items())
        fees = sum(v * fx[k] / 100 for k, v in bank.fees.items())
        records.append(dict(day=day, pnl=money(row["pnl"] - fees), gap=money(gap),
                            transit=bank.in_transit(fx), fees=money(fees),
                            available={k: v / 100 for k, v in free.items()}))
    if not records:
        raise ValueError("empty path")
    return dict(days=records, transfers=bank.log, terminal_pnl=records[-1]["pnl"],
                peak=max(r["gap"] for r in records), gap_days=money(sum(r["gap"] for r in records)),
                breach_days=sum(r["gap"] > 0 for r in records))


def simulate(data):
    model = data["simulation"]
    if any(type(model[k]) is not int or model[k] < 1 for k in ("paths", "days")):
        raise ValueError("positive integer days and paths required")
    sample = []
    worst = None
    for i in range(model["paths"]):
        seed = model["seed"] + i
        market = list(market_path(data, generate(model, seed)))
        managed = evaluate(data, market, data["routes"])
        passive = evaluate(data, market, [])
        sample.append(dict(seed=seed, loss=-managed["terminal_pnl"], peak=managed["peak"],
                           passive=passive["gap_days"], managed=managed["gap_days"]))
        if worst is None or managed["peak"] > worst["peak"]:
            worst = dict(managed, seed=seed, shocks=[m["shock"] for m in market])
    count = len(sample)
    return dict(paths=count, confidence=model["confidence"], worst=worst,
                loss=tail([s["loss"] for s in sample], model["confidence"]),
                funding=tail([s["peak"] for s in sample], model["confidence"]),
                breach_fraction=sum(s["peak"] > 0 for s in sample) / count,
                increased_gap_paths=sum(s["managed"] > s["passive"] for s in sample),
                mean_gap_days={key: money(mean(s[key] for s in sample))
                               for key in ("passive", "managed")}, sample=sample)


def run_paths(data):
    base = run(data)
    horizon = max(len(data["path"]), data["simulation"]["days"])
    if any(p["kind"] != "future" and p["days"] <= horizon for p in data["positions"]):
        raise ValueError("options must expire after the horizon")
    market = list(market_path(data, data["path"]))
    policies = {"passive": [], "scheduled": data["routes"],
                "instant": [dict(r, days=0) for r in data["routes"]]}
    return dict(stress=base, sensitivities=sensitivities(data["positions"]),
                market=market, policies={k: evaluate(data, market, v) for k, v in policies.items()},
                simulation=simulate(data))
