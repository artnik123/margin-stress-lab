from .engine import money
from .pricing import number


def cents(value):
    return round(value * 100)


class Treasury:
    def __init__(self, accounts, routes, reserve):
        self.accounts = accounts
        self.routes = sorted(routes, key=lambda r: (r["days"], r["fee_bps"]))
        self.reserve = cents(number(reserve, 0))
        self.log = []
        self.adjustment = dict.fromkeys(accounts, 0)
        self.pending = []
        self.fees = dict.fromkeys(accounts, 0)
        for r in self.routes:
            a, b = r["source"], r["target"]
            if a == b or accounts[a]["currency"] != accounts[b]["currency"]:
                raise ValueError("routes require distinct accounts in one currency")
            if type(r["days"]) is not int or r["days"] < 0 or cents(number(r["limit"], 0)) < 1:
                raise ValueError("invalid route")
            if type(r["fee_bps"]) is not int or not 0 <= r["fee_bps"] < 10000:
                raise ValueError("invalid transfer fee")

    def settle(self, day):
        remaining = []
        for item in self.pending:
            if item["due"] <= day:
                self.adjustment[item["target"]] += item["amount"]
            else:
                remaining.append(item)
        self.pending = remaining

    def allocate(self, day, balances):
        self.settle(day)
        free = {k: balances[k] + self.adjustment[k] for k in balances}
        incoming = dict.fromkeys(balances, 0)
        for item in self.pending:
            incoming[item["target"]] += item["amount"]
        for r in self.routes:
            a, b = r["source"], r["target"]
            budget = max(0, free[a] - self.reserve)
            affordable = budget * 10000 // (10000 + r["fee_bps"])
            need = -free[b] - incoming[b]
            amount = min(affordable, cents(r["limit"]), need)
            if amount <= 0:
                continue
            fee = (amount * r["fee_bps"] + 9999) // 10000
            free[a] -= amount + fee
            self.adjustment[a] -= amount + fee
            self.fees[a] += fee
            due = day + r["days"]
            self.log.append(dict(day=day, due=due, source=a, target=b,
                                 amount=amount / 100, fee=fee / 100))
            if due == day:
                free[b] += amount
                self.adjustment[b] += amount
            else:
                self.pending.append(dict(target=b, amount=amount, due=due))
                incoming[b] += amount
        return free

    def in_transit(self, fx):
        return money(sum(item["amount"] * fx[item["target"]] for item in self.pending) / 100)
