#!/usr/bin/env python3
"""Turn a plain PDF invoice into an XRechnung / EN 16931 draft for review (W System POST /einvoice/extract).

Standard library only. Usage:
    export WSYSTEM_API_KEY=...        # a free key includes 3 extractions/month: https://api.wsystem.dev/account/free-key
    python pdf_to_xrechnung.py invoice.pdf [--format xrechnung|en16931|peppol-bis3]
    # review invoice.draft.json, add what the PDF does not carry, then build the XML:
    python pdf_to_xrechnung.py --create invoice.draft.json [--set buyer_reference=04011000-12345-34 ...]

Step 1 (extract) sends the PDF to /einvoice/extract. An AI model reads the PDF text layer (no OCR: scanned
PDFs return 422 no_text_layer) into the /einvoice/create JSON. Every field gets a confidence score, the lines
are recomputed against the printed totals (a mismatch blocks the build), and the draft is validated against
EN 16931 / XRechnung. The script prints the low-confidence fields, the arithmetic check and the validation
errors, and writes <name>.draft.json (and <name>.draft.xml when the data allowed a build).

Step 2 (--create) posts your reviewed JSON to /einvoice/create, which validates again and writes the XML.
--set key=value edits a field first (dotted paths, e.g. buyer.email=ap@example.com).

The result is a draft, not a guaranteed-accurate invoice: check every value against the PDF before you
send or book it. The PDF text is processed by OpenAI for step 1 (see https://wsystem.dev/privacy).
Price: 80 units per successful extraction (failed ones are not charged).
Made by W System (https://wsystem.dev/pdf-to-xrechnung).
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("WSYSTEM_API_URL", "https://api.wsystem.dev")


def post(path, body, content_type, key):
    req = urllib.request.Request(API + path, data=body, method="POST",
                                 headers={"X-API-Key": key, "Content-Type": content_type})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} from {path}: {e.read().decode('utf-8', 'replace')[:500]}")


def print_validation(v):
    errs = v.get("errors") or []
    print(f"validation: {'VALID' if v.get('valid') else 'INVALID'} ({len(errs)} errors)")
    for e in errs:
        print(f"  {e.get('rule_id')}: {e.get('message')}")


def extract(pdf, fmt, key):
    data = open(pdf, "rb").read()
    if data[:5] != b"%PDF-":
        sys.exit(f"{pdf} is not a PDF")
    d = post(f"/einvoice/extract?format={fmt}", data, "application/pdf", key)
    print(f"status: {d.get('status')}  pages: {d.get('pages')}  kind: {d.get('document_kind')}")
    rev = d.get("review") or {}
    print(f"min confidence: {rev.get('min_confidence')}  low-confidence fields: {', '.join(rev.get('low_confidence') or []) or 'none'}")
    for u in rev.get("model_uncertainties") or []:
        print(f"  model note: {u}")
    if rev.get("blocked"):
        print(f"  BLOCKED: {rev['blocked']}")
    ar = d.get("arithmetic_check") or {}
    print(f"arithmetic vs printed totals: {'all match' if ar.get('all_match') else 'MISMATCH'}")
    for row in ar.get("rows") or []:
        if not row.get("match"):
            print(f"  {row.get('check')}: computed {row.get('computed')} printed {row.get('printed')}")
    t = d.get("totals") or {}
    if t:
        print(f"totals: net {t.get('line_total')} + VAT {t.get('vat_total')} = {t.get('total_with_vat')} {t.get('currency')}")
    if d.get("validation"):
        print_validation(d["validation"])
    for s in d.get("next_steps") or []:
        print(f"next: {s}")
    base = os.path.splitext(pdf)[0]
    json.dump(d.get("invoice") or {}, open(base + ".draft.json", "w"), indent=2, ensure_ascii=False)
    print(f"wrote {base}.draft.json")
    if d.get("xml"):
        open(base + ".draft.xml", "w").write(d["xml"])
        print(f"wrote {base}.draft.xml (draft: review before sending)")
    print(d.get("disclaimer", ""))


def set_path(obj, dotted, value):
    keys = dotted.split(".")
    for k in keys[:-1]:
        obj = obj.setdefault(k, {})
    obj[keys[-1]] = value


def create(draft, sets, key):
    inv = json.load(open(draft))
    for s in sets:
        k, _, v = s.partition("=")
        set_path(inv, k, v)
    d = post("/einvoice/create", json.dumps(inv).encode(), "application/json", key)
    print_validation(d)
    if d.get("xml"):
        out = draft.replace(".draft.json", "") + ".xml"
        open(out, "w").write(d["xml"])
        print(f"wrote {out}")
    return 0 if d.get("valid") else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--format", default="xrechnung", choices=["xrechnung", "en16931", "peppol-bis3"])
    ap.add_argument("--create", metavar="DRAFT_JSON")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    a = ap.parse_args()
    key = os.environ.get("WSYSTEM_API_KEY") or sys.exit("set WSYSTEM_API_KEY (free key: https://api.wsystem.dev/account/free-key)")
    if a.create:
        return create(a.create, a.set, key)
    if not a.pdf:
        ap.error("give a PDF, or --create DRAFT_JSON")
    extract(a.pdf, a.format, key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
