# Workflow

```
main -> feature branch per member -> pull request -> code review -> merge to main -> testing -> final demo
```

- Branch names: `m1/engine-matching`, `m2/agents-market-maker`, `m3/ws-broadcaster`, `m4/order-book-ui`, `m5/explain-templates`.
- Small PRs, merged to `main` at least every 2 hours. Never push directly to `main`.
- Reviews: M1 and M3 review each other; M2 reviews M5; M4 reviews M3's schemas against the frontend types.
- Contract changes (`docs/contracts.md`, schemas) are announced in the team chat before the PR.
- Rules: no float prices, no financial calculations in the frontend, no matching logic in route handlers, the LLM never touches numbers.
- Scope freeze at T+17: bug fixes only.
- Before opening a PR: `cd backend && pytest`.
