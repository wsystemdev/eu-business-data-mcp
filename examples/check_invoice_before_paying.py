#!/usr/bin/env python3
"""Check a received supplier invoice before you pay it (W System POST /einvoice/check).

Standard library only. Usage:
    export WSYSTEM_API_KEY=...        # a free key works: https://api.wsystem.dev/account/free-key
    python check_invoice_before_paying.py invoice.xml [more.xml|.pdf ...] [--no-store] [--my-vat DE123456789]

Input: UBL or CII XML (incl. XRechnung), ZUGFeRD/Factur-X PDF, or a plain PDF (text layer only).
Checks: EN 16931 / XRechnung rules, supplier VAT ID in VIES (name compared), supplier name against
EU/UN/OFAC/UK sanctions, amounts, dates, IBAN checksum, and - against your account's own earlier
checked invoices - duplicates and a changed bank account. 5 units per invoice.

Exit code: 0 = all ok, 1 = at least one "review", 2 = at least one "hold", 3 = request error.
Use it as a gate in an AP script or CI job. Technical checks, not a payment decision or tax advice.
Made by W System (https://wsystem.dev/check-supplier-invoice-before-you-pay).
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("WSYSTEM_API_URL", "https://api.wsystem.dev")
RANK = {"ok": 0, "review": 1, "hold": 2}


def check(path, key, store=True, my_vat=None):
    data = open(path, "rb").read()
    headers = {"X-API-Key": key}
    if my_vat:  # JSON form: also checks that the invoice is addressed to your VAT ID
        body = json.dumps({"base64": base64.b64encode(data).decode(), "my_vat": my_vat, "store": store}).encode()
        headers["Content-Type"] = "application/json"
        url = API + "/einvoice/check"
    else:  # raw body form
        body = data
        headers["Content-Type"] = "application/pdf" if data[:5] == b"%PDF-" else "application/xml"
        url = API + "/einvoice/check" + ("" if store else "?store=false")
    req = urllib.request.Request(url, data=body, method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r), r.headers.get("X-Units-Remaining")


def main(argv):
    key = os.environ.get("WSYSTEM_API_KEY")
    if not key:
        sys.exit("Set WSYSTEM_API_KEY (free key: https://api.wsystem.dev/account/free-key)")
    store, my_vat, files, worst = True, None, [], 0
    it = iter(argv)
    for a in it:
        if a == "--no-store":
            store = False
        elif a == "--my-vat":
            my_vat = next(it, None)
        else:
            files.append(a)
    if not files:
        sys.exit(__doc__)
    for f in files:
        try:
            res, left = check(f, key, store, my_vat)
        except urllib.error.HTTPError as e:
            print(f"{f}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}")
            worst = max(worst, 3)
            continue
        doc = res.get("document") or {}
        seller = (doc.get("seller") or {}).get("name") or "?"
        print(f"\n{f}: {res['verdict'].upper()}  ok_to_pay={res.get('ok_to_pay')}")
        print(f"  {seller} | invoice {doc.get('invoice_number')} | {doc.get('amount_due')} {doc.get('currency')}")
        for name, c in (res.get("checks") or {}).items():
            status = c.get("result", "?") if isinstance(c, dict) else str(c)
            msg = c.get("message", "") if isinstance(c, dict) else ""
            print(f"  - {name:15} {status:8} {msg}")
        print(f"  summary: {res.get('summary')}")
        if left:
            print(f"  units left this month: {left}")
        worst = max(worst, RANK.get(res.get("verdict"), 3))
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
