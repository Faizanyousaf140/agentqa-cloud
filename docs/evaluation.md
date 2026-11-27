# QA evaluation

Run `python manage.py evaluate_qa` from `backend/`. This executes the same analysis, draft validation, and failure triage functions used by the app in rule-based mode. The command emits JSON for comparison between runs and fails if evidence, draft validation, or triage checks regress.

The `checkout-v1` corpus contains five documents with four annotated requirements and three runner outcomes. The corpus includes an explicit acceptance criterion, an ambiguous requirement, an implicit requirement, and a document with no requirements.

| Metric | Observed result |
|---|---|
| Annotated requirements found | 3 of 4 |
| Extracted requirements with exact source offsets | 3 of 3 |
| Extracted requirements matching the annotated kind, acceptance criterion, and ambiguity | 3 of 3 |
| Eligible requirements with a validated draft | 2 of 3 |
| Proposed drafts that passed validation | 2 of 2 |
| Failure categories matched, including a passing check with no failure summary | 3 of 3 |
| Application-bug classifications | 0 |
| Remote requests, billed tokens, and estimated provider cost | 0 requests, 0 tokens, $0 |

The rule-based extractor missed the implicit order-confirmation requirement. The draft coverage count measures whether any draft traces to an annotated requirement. Its effectiveness still depends on the quality of the test steps and expected outcome. The corpus is small and authored for the project, so its counts describe these fixtures.

## Live provider evaluation

Configure `GENERATION_PROVIDER` and its API key in the environment, then run `python manage.py evaluate_qa --live`. The command sends the bundled checkout fixtures to the configured OpenAI or Anthropic model and uses the application's source and draft validators. Draft generation receives the source fixture as context. Retrieval quality can be measured separately with the retrieval corpus.

The run makes at most 11 model requests for `checkout-v1`. It reports model name, draft coverage, exact evidence, failure classifications, and the provider-reported input and output token counts. To estimate USD cost, supply both `--input-usd-per-million` and `--output-usd-per-million` with rates for the configured model. The JSON records `null` for total token use or cost when the provider omits usage. Cost is an estimate from the supplied rates and may differ from provider billing.
