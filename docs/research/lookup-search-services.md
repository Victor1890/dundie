# Search services for the Lookup

Research for [#182](https://github.com/Victor1890/dundie/issues/182). Pages checked on 2026-12-28. Nothing was signed up for, so no keyed service was timed.

## Answer

- **First choice: Tavily** with `include_answer`. It returns an answer, gives 1,000 free credits each month, needs no card, and is one HTTP call.
- **Backup: Linkup** with `outputType: "sourcedAnswer"`, `depth: "fast"`. More free calls and clearer rights to reuse the answer, but the free credit needs a "professional" email.
- No candidate documents a length limit on the answer. The backend must cut it to one sentence of about 25 words.

## Comparison

"Claim" means the vendor says so and it was not measured here.

| Service | Direct answer | Free | Card | Answer time | Keeps the query |
|---|---|---|---|---|---|
| Tavily | Yes (`include_answer`) | 1,000 credits/month ([1]) | No ([1]) | Not documented for answers. 180 ms p50 for `/search`, claim ([2]) | No fixed period ([3]) |
| Linkup | Yes (`sourcedAnswer`) | $20, topped up monthly, about 3,300 answers ([5]) | Not documented | About 1 s for `fast` search, claim; answer step not documented ([6]) | Not documented ([8]) |
| Exa | Yes (`/answer`) | $10/month, about 2,000 answers ([9]) | May be asked, to verify ([9]) | Not documented ([10]) | No fixed period ([12]) |
| You.com | Yes (Answer API) | $100 once, gone after 90 days ([13]) | No ([13]) | 2.67 s p50, claim ([14]) | No fixed period ([15]) |
| Brave Answers | Yes | $5/month ([17]) | Yes ([17]) | "Under 4.5 s on average", claim ([18]) | Up to 90 days ([20]) |
| Wikipedia | No, article text | Free, no account | No | 0.55 to 1.05 s, measured | Not checked |
| DuckDuckGo Instant Answer | Only for a bare topic | Free, no account | No | 0.26 to 0.73 s, measured | Not checked |

All of these are plain HTTPS with JSON. No SDK is needed.

## Candidates

### Tavily

- `include_answer: "basic"` adds an `answer` field. `"advanced"` is longer. There is no length setting. `basic`, `fast` and `ultra-fast` search depths cost 1 credit ([4]).
- The terms give Tavily a perpetual licence to store queries, allow training on them, and allow sharing them with vendors and search providers ([21] sections 6.5, 7, 9.2).
- The terms do not forbid showing or speaking the answer. Output must not be presented as human-made (6.6). Use is for "internal business purposes" (section 2); what that means for a hobby app is not stated.

### Linkup

- `sourcedAnswer` returns `answer` and `sources` ([7]). $0.006 per call for `flash`, `fast` and `standard` ([5]).
- `fast` does not follow instructions written in the query, so "answer in one sentence" probably needs `standard` (1 to 3 s, claim) ([6]).
- Terms: you may use, reproduce and modify answers for your own and your end users' needs (Art. 4.2). Prompts may be used for training (Art. 6.5) ([22]).
- Zero data retention is Enterprise only ([8]).

### Exa

- `/answer` takes a `systemPrompt`, the only documented way here to ask for a short answer. It is not a hard limit ([10]).
- Query data is used to train models ([12]).
- The terms forbid displaying or reproducing what you get from the service unless the terms or written consent allow it (section 4.2(a)) ([11]). That is why it is not the backup.

### You.com

- Answer API: question up to 400 characters, returns Markdown with citation numbers that would have to be removed before speaking ([14]). $5 per 1,000 ([13]).
- Dropped: the free credit expires, and 2.67 s p50 leaves no room in a 3 s budget.
- Trains its own models: the privacy policy says no ([15]), the terms say Content may be used to train (4.5) ([16]).

### Brave

- Answers is an OpenAI-style endpoint that streams by default, takes one user message and has no general length setting ([18]).
- Dropped: needs a card and is slower than the budget. The plain Search plan returns links, not an answer.
- The terms forbid storing or caching results beyond what is needed to run the app (3(b)(i)) ([19]).

### No account

- **DuckDuckGo** ([23]): full questions returned nothing in all 5 tries (for example "Who won the 2022 World Cup?"). "Mount Everest" returned an abstract. Terms for this API were not found.
- **Wikipedia** ([24]): searching with the whole question found the wrong or a loose page in 4 of 5 tries (the last Super Bowl gave Super Bowl XXXVI). Text is CC BY-SA 4.0 ([25]). Clients need an identifying User-Agent ([26]).
- Neither is usable as the only source for the Lookup.

### Dropped

- **Perplexity Sonar**: no free tier documented ([27]), and Sonar is being moved to the Agent API ([28]).
- **Serper**: 2,500 free queries, no card, but it returns Google results; an answer box is not documented on its site ([29]).
- **SerpApi**: 250 free searches a month ([30]); `answer_box` exists only when Google shows one ([31]). Queries kept 31 days ([32]).
- **Wikidata**: needs structured queries, not plain English.
- **SearXNG** (self-hosted): returns results, not a written answer. JSON output must be turned on ([33]). Its built-in answerers are only random and statistics ([34]).

## Still unknown

- Real answer time and answer length for Tavily and Linkup, from this machine. This needs keys and about 20 real questions.
- How often Tavily's `answer` is right for fresh events such as last night's match.
- Whether Linkup accepts the owner's email address for the free credit.
- How long Tavily and Linkup keep a query in practice.

## Sources

1. https://docs.tavily.com/documentation/api-credits
2. https://www.tavily.com/
3. https://www.tavily.com/privacy
4. https://docs.tavily.com/documentation/api-reference/endpoint/search
5. https://docs.linkup.so/pages/documentation/platform/pricing
6. https://docs.linkup.so/pages/documentation/endpoints/search/overview
7. https://docs.linkup.so/pages/documentation/api-reference/endpoint/post-search
8. https://docs.linkup.so/pages/security-and-privacy/overview
9. https://exa.ai/pricing
10. https://exa.ai/docs/reference/answer
11. https://exa.ai/terms-of-service
12. https://exa.ai/privacy-policy
13. https://you.com/docs/administration/billing
14. https://you.com/docs/guides/answer
15. https://you.com/privacy
16. https://you.com/terms
17. https://api-dashboard.search.brave.com/documentation/pricing
18. https://api-dashboard.search.brave.com/documentation/services/answers
19. https://api-dashboard.search.brave.com/terms-of-service
20. https://api-dashboard.search.brave.com/privacy-policy
21. https://www.tavily.com/terms
22. https://www.linkup.so/terms-of-use
23. https://api.duckduckgo.com/
24. https://en.wikipedia.org/w/api.php
25. https://en.wikipedia.org/w/api.php?action=query&meta=siteinfo&siprop=rightsinfo&format=json
26. https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits
27. https://docs.perplexity.ai/docs/getting-started/pricing
28. https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview
29. https://serper.dev/
30. https://serpapi.com/pricing
31. https://serpapi.com/direct-answer-box-api
32. https://serpapi.com/legal
33. https://docs.searxng.org/dev/search_api.html
34. https://docs.searxng.org/dev/answerers/builtins.html
