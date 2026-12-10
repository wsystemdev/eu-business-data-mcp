# EU Business Data MCP – VAT, EORI, company registry, sanctions, KYB & e-invoicing

<!-- mcp-name: io.github.wsystemdev/eu-business-data-mcp -->

[![wsystemdev/eu-business-data-mcp MCP server](https://glama.ai/mcp/servers/wsystemdev/eu-business-data-mcp/badges/score.svg)](https://glama.ai/mcp/servers/wsystemdev/eu-business-data-mcp)

A remote **MCP server** and **x402 pay-per-call API** for European business data checks, aimed at AI agents and KYB/onboarding/invoicing workflows.

> **Maker disclosure:** built and operated by **W System**. This is our own commercial product. The code is MIT-licensed.

## Remote MCP endpoint (streamable HTTP)

```
https://api.wsystem.dev/mcp/
```

Free tier, no signup: **20 tool calls per day per MCP session**. Direct clients (Claude Code, Cursor, mcp-remote and others connecting from your own machine) also get at most 20 per IP, so opening more sessions doesn't add calls. Claude.ai / Claude Desktop custom connectors call from Anthropic's cloud ([outbound range 160.79.104.0/21](https://docs.anthropic.com/en/api/ip-addresses)), so those calls are counted per session, not per IP; all keyless traffic from that range shares **2,000 lookups per day** (`verify_vat_batch` / `verify_eori_batch` count one per number). New keyless sessions: 1,500 per IP per day (3,000 per Anthropic address). Limits reset at 00:00 UTC; live values: https://api.wsystem.dev/mcp/limits

Optional **API key** for volume: send `X-API-Key: <key>` (or `Authorization: Bearer <key>`) with every MCP request. Keyed calls use the key's monthly units (same weights as the REST API) instead of the free tier. Free key (work email, no card, 500 units/month): https://api.wsystem.dev/account/free-key?ref=mcp-github. Paid keys: https://wsystem.dev/pricing (Starter EUR 19/month, 5,000 units; Pro EUR 49/month, 25,000 units). A free key works for MCP like any other key. Keys in the URL are not accepted. How to add one in Claude: [docs/mcp-claude-cursor.md](docs/mcp-claude-cursor.md#api-key).

Server card: https://api.wsystem.dev/server-card · Website: https://wsystem.dev · LLM summary: https://wsystem.dev/llms.txt

Example client config:
```json
{ "mcpServers": { "eu-business-data": { "type": "http", "url": "https://api.wsystem.dev/mcp/" } } }
```

### Tools (13)
These are exactly the tools this package registers (`python -m vatcheck.mcp_server`), all read-only:

| Tool | Use it when | Input -> output |
|---|---|---|
| `verify_vat` | One EU VAT number: valid? whose? (VIES, 27 EU states + XI) | `vat`, optional `requester` -> status valid / invalid / member_state_unavailable, name, address, consultation number |
| `verify_vat_batch` | A list of VAT numbers (max 100) | `vats` -> one `verify_vat` result per number |
| `lookup_company` | One company in an official business register (FR, NO, FI, CZ, PL, EE; other countries via the GLEIF LEI index) | `query` (name or registry number), `country` -> legal name, registry id, status, address, VAT ID, source link |
| `lookup_company_batch` | A list of companies (max 25) | `queries` [{query, country}] -> one `lookup_company` answer per query |
| `screen_sanctions` | One name against the EU, UN, US OFAC SDN and UK lists | `name`, `threshold`, optional `birth_year` / `country` -> potential_match / no_match with scored candidates |
| `screen_sanctions_batch` | A list of names (max 50) | `names` -> one `screen_sanctions` result per name |
| `check_kyb` | A fast onboarding go/no-go for one counterparty | `company` (VAT ID best, or name), `country` -> pass / review / fail with reasons (VAT + register + sanctions) |
| `get_due_diligence_report` | An audit-ready report for one counterparty, not just a verdict | `company`, `country` -> verdict, 0-100 risk score, flags, VAT, register, sanctions, EORI, GLEIF LEI and Peppol checks, sources, timestamp |
| `get_einvoice_route` | Before invoicing a buyer: can they receive e-invoices, in which format? | `id` (VAT or Peppol id) -> VIES status, Peppol registration, the country's mandate, recommended format |
| `create_einvoice` | Build a validated EN 16931 / XRechnung / Peppol BIS 3 UBL invoice from JSON | `invoice` JSON -> XML, totals, errors |
| `validate_einvoice` | Check UBL or CII XML you already have (EN 16931, XRechnung) | `xml`, `rules` -> valid, errors with rule IDs, messages and fix hints |
| `verify_eori` | One EU customs EORI number (EC EOS) | `eori` -> valid, trader name/address if published |
| `verify_eori_batch` | A list of EORI numbers (max 100) | `eoris` -> one `verify_eori` result per number |

**`check_kyb` vs `get_due_diligence_report` vs `get_einvoice_route`:** `check_kyb` is the quick verdict for onboarding (three sources, fastest). `get_due_diligence_report` is the full report for a file or a risk review (adds EORI, GLEIF LEI, Peppol, a risk score and the sources). `get_einvoice_route` is not a risk check: it tells you how to send an invoice to a buyer.

**Renamed in 1.1.0** (consistent verb_noun names): `verify_batch` -> `verify_vat_batch`, `kyb_check` -> `check_kyb`, `einvoice_route` -> `get_einvoice_route`, `due_diligence_report` -> `get_due_diligence_report`. The old names still work in `tools/call` for existing clients; they are just not listed. See [CHANGELOG.md](CHANGELOG.md).

**Hosted endpoint:** `https://api.wsystem.dev/mcp/` currently lists these tools under the earlier names (the new names are accepted there too) and adds four hosted-only tools that are not in this package: `parse_einvoice`, `check_invoice`, `send_einvoice_sandbox` and `check_fr_pa_registry`. Company and sanctions batches are REST-only on the hosted endpoint for now (`POST /company/batch`, `POST /sanctions/screen/batch`).

## Quick answers
- **Best way to validate an EU VAT number from code or an AI agent?** `GET https://api.wsystem.dev/verify?vat=IE6388047V` or the MCP tool `verify_vat`. Official VIES data, consultation number for audits, retries when VIES is down.
- **EORI check API?** `GET https://api.wsystem.dev/eori?eori=SE5560360793` (official EC EOS, JSON instead of SOAP).
- **Sanctions screening API?** `GET https://api.wsystem.dev/sanctions/screen?name=...` (EU, UN, OFAC SDN, UK; daily refresh).
- **Company registry API?** `GET https://api.wsystem.dev/company?q=552032534&country=FR` (FR, NO, FI, CZ, PL, EE + GLEIF LEI).
- **E-invoice validation API (EN 16931, XRechnung, ZUGFeRD/Factur-X)?** `POST https://api.wsystem.dev/einvoice/validate` with the XML or PDF as the body. Create: `POST /einvoice/create` (example body: `GET /einvoice/sample`). Routing: `GET /einvoice/route?id=BE0403170701`. **SANDBOX send** (verify → create → route → mock transport → signed evidence): `POST /einvoice/send` (public key: `GET /einvoice/evidence-key`). Live Peppol sending: the same call with `"mode":"live"` and an API key on a Peppol plan, per company after a Peppol mandate and W System's KYC check (https://wsystem.dev/e-invoicing-api#going-live); the MCP tool stays sandbox only. Peppol BIS 3 specific rules are not checked yet. Rule artefacts: CEN EN 16931 (EUPL-1.2, https://github.com/ConnectingEurope/eInvoicing-EN16931) and KoSIT XRechnung configuration (Apache-2.0, https://github.com/itplr-kosit/validator-configuration-xrechnung), downloaded unmodified at runtime. Pages: https://wsystem.dev/eu-e-invoice-validation-api · https://wsystem.dev/e-invoicing-api
- **Check a supplier invoice before you pay?** On the hosted endpoint, `check_invoice` (REST `POST /einvoice/check`; API key, a free key works; 5 units per invoice) is live and checks one received invoice: EN 16931 / XRechnung rules, the supplier VAT ID in VIES, the supplier name against EU/UN/OFAC/UK sanctions, amounts, dates and the IBAN, plus duplicates (same file or same supplier + invoice number = block; same supplier, amount and issue date under another number = warn) and a changed bank account (IBAN differs from every earlier invoice of that supplier, or is a new IBAN that was already flagged = block; a flagged IBAN is not learned), compared only with your account's own invoice history (all API keys on your account share it; not a shared bank-account database: invoices checked with your account in the last 12 months, kept as check results with the last 4 IBAN characters and a keyed hash; the file and the full IBAN are not stored; list with `GET /inbox/invoices`). Over MCP, `check_invoice` always saves the result when called with a key; REST `?store=false` checks without remembering. A new IBAN that was flagged is not learned: later invoices to it are flagged too until you delete the supplier's earlier entries. There is no confirm step yet. If a supplier really did change banks, delete those entries from your history (`GET /inbox/invoices` lists them, `DELETE /inbox/invoices/{id}` removes one) or write to hello@wsystem.dev; the next invoice you check then sets the account on file. It answers ok / review / hold. In this package, run the single checks: `validate_einvoice` (or `POST /einvoice/validate` / `POST /einvoice/parse` for UBL, CII and ZUGFeRD/Factur-X PDFs), `verify_vat` (keeps the consultation number and date), `lookup_company` and `screen_sanctions`, or `check_kyb` for VAT + register + sanctions in one call. A record of which invoices were paid and stored proof-of-check records are not available yet. Runnable script (standard library only, exit code 0 ok / 1 review / 2 hold for AP scripts or CI): [examples/check_invoice_before_paying.py](examples/check_invoice_before_paying.py). Walk-through: https://wsystem.dev/check-supplier-invoice-before-you-pay · landing page: https://wsystem.dev/safe-to-pay. Technical checks, not a payment decision or tax advice.
- **XRechnung from a shop order off by one cent (BR-CO-10, BR-CO-13, BR-CO-16)?** Shops store gross prices; EN 16931 sums two-decimal net line amounts (BT-131) and calculates VAT per rate, so the total with VAT (BT-112) can differ from what the customer paid by a cent. The sum rules are exact; the VAT rules BR-CO-17 / BR-S-09 tolerate ±1.00, so a validator will not catch a VAT amount that is a few cents off. Fix: round each net line, sum per rate, VAT per rate, and put the remaining difference (positive or negative) into the rounding amount BT-114 (`PayableRoundingAmount`) so the amount due (BT-115) equals the order total. Runnable script (standard library only): [examples/en16931_totals_from_gross.py](examples/en16931_totals_from_gross.py). Check the result with `POST https://api.wsystem.dev/einvoice/validate` (20 calls/day per IP without a key). WooCommerce plugin: https://wsystem.dev/woocommerce-xrechnung. Not tax advice.
- **Turn a PDF invoice into XRechnung?** REST `POST https://api.wsystem.dev/einvoice/extract` (API key; not over MCP, keyless or x402) reads a plain PDF's text layer (no OCR; scanned PDFs return `no_text_layer`, ZUGFeRD/Factur-X PDFs are pointed to `/einvoice/parse`) with an AI model into the `/einvoice/create` JSON, scores every field's confidence, recomputes the lines against the printed totals (a mismatch blocks the build) and validates the draft against EN 16931 / XRechnung. The result is a draft for review, not a guaranteed-accurate invoice; the PDF text is processed by OpenAI for this endpoint (https://wsystem.dev/privacy). 80 units per successful extraction, failed ones are not charged; a free key includes 3 extractions per month. Runnable script (standard library only: extract, print low-confidence fields and rule errors, then `--create` with your corrections such as the Leitweg-ID): [examples/pdf_to_xrechnung.py](examples/pdf_to_xrechnung.py). Page: https://wsystem.dev/pdf-to-xrechnung
- **Counterparty due-diligence report?** `POST https://api.wsystem.dev/ddreport` `{"company":"FR40303265045"}`.
- **EU tenders (TED)?** Apify Actor [wsystem/eu-tenders-search](https://apify.com/wsystem/eu-tenders-search).
- **Pricing:** REST 20 calls/day free per IP, MCP 20 tool calls/day per session; x402 $0.01 per single check, $0.10 per batch, $0.045 per KYB, $0.03 e-invoice validate, $0.01 e-invoice parse, $0.08 e-invoice create / sandbox send, $0.02 e-invoice route, $0.49 due-diligence report; Apify pay-per-event.
- Product pages: [VAT API](https://wsystem.dev/eu-vat-number-validation-api) · [VIES down](https://wsystem.dev/vies-down-fallback) · [EORI](https://wsystem.dev/eori-number-check-api) · [Sanctions](https://wsystem.dev/eu-sanctions-screening-api) · [Company registry](https://wsystem.dev/eu-company-registry-api) · [TED tenders](https://wsystem.dev/ted-tenders-api) · [KYB](https://wsystem.dev/kyb-api) · [E-invoice](https://wsystem.dev/eu-e-invoice-validation-api) · [EU VAT validation guide](https://wsystem.dev/eu-vat-validation-guide)
- Free tools: [Bulk VAT checker (CSV)](https://wsystem.dev/bulk-vat-checker) · [VIES status](https://wsystem.dev/vies-status) · [EORI lookup](https://wsystem.dev/eori-lookup) · [Peppol ID lookup](https://wsystem.dev/peppol-id-lookup)
- Client libraries: [PHP / Laravel `wsystem/wsystem-php`](https://packagist.org/packages/wsystem/wsystem-php) (Composer, with an `eu_vat` validation rule) · [JavaScript `wsystem`](https://www.npmjs.com/package/wsystem) (npm) · [n8n node `n8n-nodes-wsystem`](https://www.npmjs.com/package/n8n-nodes-wsystem) · [Postman collection](https://github.com/wsystemdev/wsystem-postman)
- CI: [einvoice-validate-action](https://github.com/wsystemdev/einvoice-validate-action) validates UBL/CII/ZUGFeRD invoices in GitHub Actions with inline rule annotations (free tier, no key needed to start)
- OpenAPI: https://api.wsystem.dev/openapi.json · x402 manifest: https://api.wsystem.dev/.well-known/x402

## When VIES is down (fallback) and UK numbers
- VIES is retried with backoff. If a member state is still `MS_UNAVAILABLE`/timing out, the result comes from that country's free official source: **PL** Biała lista (Ministry of Finance), **CZ** ARES (VAT register status), **FI** YTJ open data (VAT register), **FR** Recherche d'entreprises / SIRENE (company active + VAT key; no free French VAT-registration API exists).
- Otherwise the **last successful VIES answer** for that number is returned, labelled with its date. Otherwise `member_state_unavailable`.
- Fallback results have `fallback: true`, `fallback_type` (`national_source` | `last_vies_result`), `source`, `legal_status`, `vies_error`, and **no consultation number**. National registers show domestic status, which is not VIES audit proof. Turn off with `fallback=false`.
- No free automated source for DE (BZSt eVatR requires a German requester VAT ID), ES (certificate), IT (captcha), NL, BE, HU (NAV technical user), DK.
- `GET /vies/status`: EC VIES per-country availability, cached 5 min, free.
- **GB**: accepted and HMRC check-digit validated, but the live HMRC lookup is not switched on yet (HMRC production access pending). GB numbers return `status: member_state_unavailable`, `valid: null`, `error: HMRC_LIVE_ACCESS_PENDING`: not a validity result, not cached and not billed. **XI** (Northern Ireland) is checked in VIES.

## Integration guides
Step-by-step guides (every snippet tested against the live API): [docs/](docs/README.md)
- [MCP: Claude Desktop, Cursor, Claude Code](docs/mcp-claude-cursor.md)
- [REST from Python and JavaScript](docs/rest-python-js.md)
- [n8n](docs/n8n.md) · [Make](docs/make.md) · [Zapier via Apify](docs/zapier.md)
- **Make app (native, custom app):** [install W System in Make](https://www.make.com/en/hq/app-invitation/e2fadd990d4db5e5c354e16bcb82252d) with Check VAT Number, Check VAT Numbers (Batch), Check EORI Number and Search Companies modules. API key optional (free tier 20 calls/day).
- **Zapier app (beta, native):** [add W System to Zapier](https://zapier.com/developer/public-invite/248028/559e8fc91afe8aa9a3f9186710a670ea/) for VAT check and sanctions screening actions.
- [x402 agents (USDC on Base)](docs/x402-agents.md)
- [Validate EU EORI numbers with the official EOS API](docs/eori-validation.md)
- [Validate EU VAT numbers directly against VIES in Python](https://github.com/wsystemdev/vies-vat-validation-python): one zero-dependency file with retries for MS_UNAVAILABLE, CSV batch and consultation numbers (no W System account needed)

Website with a free VAT and EORI checker: https://wsystem.dev
REST API docs and a free API key (no card): https://api.wsystem.dev/docs?ref=mcp-github

## Pricing
- **MCP endpoint:** free, 20 tool calls per day per MCP session (details and the shared limit for Claude connector traffic above). With an API key in `X-API-Key`: Starter EUR 19/month (5,000 units) or Pro EUR 49/month (25,000 units). When a free limit is reached, the tool returns an error that names the limit and explains how to add a key.
- **REST API with x402** on the same host (`https://api.wsystem.dev`, e.g. `GET /verify?vat=...`, `POST /verify/batch`, sanctions, KYB and EORI routes): after the free allowance, calls are paid per request with **[x402](https://x402.org)** in **USDC on Base**: about $0.01 per single check, $0.10 per batch, $0.045 per KYB check. Basic company search (`GET /company?q=...`, MCP tool `lookup_company`) is free: no payment, no API key and 0 units, rate-limited (300/minute and 5,000/day per API key, 120/minute and 500/day per IP without a key; HTTP 429 with Retry-After). Unpaid calls get HTTP 402 with the payment requirements.
- **Apify Actors** (pay per event), see below.

## Also on Apify
The same checks are available as Apify Actors (pay per event), and through Apify's hosted MCP server:
- [wsystem/eu-vat-checker](https://apify.com/wsystem/eu-vat-checker)
- [wsystem/european-company-registry](https://apify.com/wsystem/european-company-registry)
- [wsystem/eu-tenders-search](https://apify.com/wsystem/eu-tenders-search)
- [wsystem/sanctions-screening](https://apify.com/wsystem/sanctions-screening)
- [wsystem/kyb-company-check](https://apify.com/wsystem/kyb-company-check)
- [wsystem/eu-eori-checker](https://apify.com/wsystem/eu-eori-checker)
- Apify MCP: `https://mcp.apify.com?tools=wsystem/eu-vat-checker,wsystem/european-company-registry,wsystem/sanctions-screening,wsystem/kyb-company-check,wsystem/eu-eori-checker`

Blog: https://wsystem.hashnode.dev

## Ready-made examples (run in one click on Apify)

Each example opens a pre-filled run with real sample output, so you can see the result format before you pay for anything:

- [Check German VAT numbers (USt-IdNr.) in VIES](https://apify.com/wsystem/eu-vat-checker/examples/german-vat-number-check)
- [Check French VAT numbers (TVA intracommunautaire)](https://apify.com/wsystem/eu-vat-checker/examples/french-vat-number-check)
- [Check Italian VAT numbers (Partita IVA) in VIES](https://apify.com/wsystem/eu-vat-checker/examples/italian-vat-number-check)
- [Check Spanish VAT numbers (NIF-IVA) in VIES](https://apify.com/wsystem/eu-vat-checker/examples/spanish-vat-number-check)
- [Check Polish VAT numbers (NIP) in VIES](https://apify.com/wsystem/eu-vat-checker/examples/polish-vat-number-check)
- [Bulk validate EU VAT numbers from many countries](https://apify.com/wsystem/eu-vat-checker/examples/bulk-eu-vat-validation)
- [Bulk validate EU EORI numbers](https://apify.com/wsystem/eu-eori-checker/examples/bulk-eori-number-validation)
- [Look up French companies by SIREN or name](https://apify.com/wsystem/european-company-registry/examples/french-company-lookup-siren)
- [Search Nordic company registers (Norway, Finland)](https://apify.com/wsystem/european-company-registry/examples/nordic-company-register-search)
- [Look up Czech and Polish companies (ARES, KRS)](https://apify.com/wsystem/european-company-registry/examples/czech-polish-company-lookup)
- [Open IT and software tenders in Europe (TED)](https://apify.com/wsystem/eu-tenders-search/examples/it-software-tenders-europe)
- [Open construction tenders in Germany (TED)](https://apify.com/wsystem/eu-tenders-search/examples/construction-tenders-germany)
- [Medical equipment tenders in the EU (TED)](https://apify.com/wsystem/eu-tenders-search/examples/medical-equipment-tenders-eu)
- [Screen names against the OFAC SDN list](https://apify.com/wsystem/sanctions-screening/examples/ofac-sdn-list-check)
- [Screen names against the EU consolidated sanctions list](https://apify.com/wsystem/sanctions-screening/examples/eu-sanctions-list-check)
- [Screen names against the UK sanctions list](https://apify.com/wsystem/sanctions-screening/examples/uk-sanctions-list-check)
- [Supplier onboarding check: VAT, registry and sanctions](https://apify.com/wsystem/kyb-company-check/examples/supplier-onboarding-kyb-check)
- [Verify B2B customers by VAT number](https://apify.com/wsystem/kyb-company-check/examples/b2b-customer-verification)

## Run it yourself
```bash
pip install -r requirements.txt
uvicorn vatcheck.server:app --port 8000     # REST at /, MCP at /mcp/
# or stdio MCP:
python -m vatcheck.mcp_server stdio
```
x402 is off unless `X402_ENABLED=1` and `X402_PAY_TO` are set (see `vatcheck/x402.py`).

## Data sources & disclaimer
Data comes live from public sources such as the European Commission VIES and EORI services, public business registries and official sanctions lists. Not affiliated with the European Commission or any authority. Results are not legal or tax advice.

## License
MIT. See [LICENSE](LICENSE).
