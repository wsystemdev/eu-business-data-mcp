#!/usr/bin/env python3
"""EN 16931 / XRechnung totals from shop (gross) prices, without 1-cent errors.

Shops store prices including VAT; EN 16931 adds up two-decimal net line amounts
and calculates VAT per rate. Done naively, the e-invoice ends up one cent away
from what the customer paid and fails BR-CO-10 / BR-CO-13 / BR-CO-16. This script
rounds each net line, sums per rate, calculates VAT per rate and puts the
remaining difference into the rounding amount BT-114, so BT-115 = order total.

Standard library only.  Usage:
    python3 en16931_totals_from_gross.py 3x19.99@19 1x12.99@7
Each argument is QTYxGROSS_UNIT_PRICE@VAT_RATE.

Check the XML you build from these numbers with the official rules, e.g.
    curl -s -X POST https://api.wsystem.dev/einvoice/validate \
      -H "Content-Type: application/xml" --data-binary @invoice.xml
(20 calls/day per IP without a key). Not tax advice: which VAT amount you state
is a bookkeeping decision; note BR-CO-17 / BR-S-09 tolerate +/-1.00 on the VAT
amount, so a validator will not catch a VAT amount that is a few cents off.
Walk-through: https://wsystem.dev/woocommerce-xrechnung
"""
import sys
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP


def r2(x):
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def en16931_totals(lines):
    """lines: (qty, gross unit price, VAT rate %) as the shop stores them."""
    net_lines, by_rate = [], defaultdict(D)
    order_total = D(0)
    for qty, gross, rate in lines:
        qty, gross, rate = D(str(qty)), D(str(gross)), D(str(rate))
        order_total += r2(qty * gross)                 # what the customer paid
        net = r2(qty * gross / (1 + rate / 100))       # BT-131, 2 decimals
        net_lines.append(net)
        by_rate[rate] += net                           # BT-116 per rate
    vat = {rate: r2(base * rate / 100) for rate, base in by_rate.items()}  # BT-117
    line_total = sum(net_lines, D(0))                  # BT-106 = sum of BT-131
    vat_total = sum(vat.values(), D(0))                # BT-110 = sum of BT-117
    with_vat = line_total + vat_total                  # BT-112 = BT-109 + BT-110
    rounding = order_total - with_vat                  # BT-114
    return {"order_total": order_total, "lines": net_lines, "breakdown": dict(by_rate),
            "vat": vat, "BT-106": line_total, "BT-109": line_total, "BT-110": vat_total,
            "BT-112": with_vat, "BT-114": rounding, "BT-115": with_vat + rounding}


def parse(arg):
    qty, rest = arg.lower().split("x", 1)
    price, rate = rest.split("@", 1)
    return qty, price, rate


if __name__ == "__main__":
    args = sys.argv[1:] or ["3x19.99@19", "1x12.99@7"]
    t = en16931_totals([parse(a) for a in args])
    print("customer paid      ", t["order_total"])
    for i, n in enumerate(t["lines"], 1):
        print(f"line {i} net (BT-131) ", n)
    for rate in t["breakdown"]:
        print(f"{rate}%: taxable (BT-116) {t['breakdown'][rate]}  VAT (BT-117) {t['vat'][rate]}")
    for k in ("BT-106", "BT-109", "BT-110", "BT-112", "BT-114", "BT-115"):
        print(f"{k:<19}", t[k])
    if t["BT-114"]:
        print(f"-> write <cbc:PayableRoundingAmount currencyID=\"EUR\">{t['BT-114']}</cbc:PayableRoundingAmount> "
              "before PayableAmount")
