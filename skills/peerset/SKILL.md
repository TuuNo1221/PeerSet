---
name: peerset
description: Compare one issuer with four public peers, defend peer selection from filings, and export the effect of exclusion on implied equity value.
---

For a ticker supplied by the analyst, call compare_equity. If the symbol is ambiguous, present the returned exchange choices. Report the selected peers, selection reasons, metric, usable peer count, valuation currency, and effect of dropping the last-ranked peer. Preserve coverage and comparability cautions.

For current sector research, call sector_brief with sector adtech or cybersecurity and refresh true. Cite the close date, revenue period and filing links separately. Identify cached or unavailable feeds. Use sector_comps with the returned ad-tech snapshot ID and an excluded ticker for current-price sensitivity on the reviewed FY2025 financial basis. Use the following workflow for the frozen case.

Call get_peer_evidence with no arguments for the roster. Read each company's evidence one ticker at a time. For each peer, record the customer or product overlap, a meaningful limitation, and the filing URL. Rank the weakest business match before requesting multiples. If a financial metric is missing or differently defined, preserve that limitation.

Call run_comps with the chosen exclusion for a compact base-versus-exclusion comparison. Compare each endpoint with the base under the same accounting assumption. Report dollars per share, relative change, currency, date, and excluded ticker. Check other_exclusions_at_same_price before interpreting the change. Request all five scenarios with an empty call when the analyst asks for the full table.

Use export_valuation when an analyst requests files. Pass the peer actually chosen. Cite the source of qualitative claims and the workbook scenario row for arithmetic.
