---
name: peerset
description: Compare one issuer with four public peers, defend peer selection from filings, and export the effect of exclusion on implied equity value.
---

Call get_peer_evidence with no arguments for the roster. Read each company's evidence one ticker at a time. For each peer, record the customer or product overlap, a meaningful limitation, and the filing URL. Rank the weakest business match before requesting multiples. If a financial metric is missing or differently defined, preserve that limitation.

Call run_comps with the chosen exclusion for a compact base-versus-exclusion comparison. Compare each endpoint with the base under the same accounting assumption. Report dollars per share, relative change, currency, date, and excluded ticker. Check other_exclusions_at_same_price before interpreting the change. Request all five scenarios with an empty call when the analyst asks for the full table.

Use export_valuation when an analyst requests files. Pass the peer actually chosen. Cite the source of qualitative claims and the workbook scenario row for arithmetic.
