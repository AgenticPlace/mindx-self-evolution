---
name: summarise-web-page
description: Fetch a URL and produce a 3-sentence summary.
version: 0.1.0
author: mindx-self-evolution
created_by: agent
pinned: false
category: bdi-research
postconditions:
- belief.url_fetched=true
- belief.summary_written=true
tags:
- web
- summarise
- research
created_at: 1762000000.0
updated_at: 1762000000.0
---

I fetch the URL using the http tool. Then I extract the page body. Then I
ask the LM to produce a 3-sentence summary capturing the main thesis, the
key evidence, and the most important caveat. I store the summary in
beliefs under `summary` and mark `url_fetched=true` and
`summary_written=true`.
