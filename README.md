# Related FAQ suggestions for nonprofit support

Run the focused decision test first:

```sh
python3 -m pytest -q
```

For a live request, set `INFRAI_API_KEY` and type a nonprofit user's question:

```sh
INFRAI_API_KEY=your-key python3 src/faq_suggester.py "When should volunteers get reminders?"
```

The expected result is JSON suggestions with `question`, `answer`, `score`, and `category`. A campaign question should put `campaign reporting` first; a donor receipt question should put `donor receipts` first. The local test supplies the vector search and rerank results, so it is deterministic and needs no network.

## Architecture decision record

Context: support staff type questions while handling donor receipts, volunteer reminders, and campaign reporting. The useful decision is the FAQ entry to show next, not a generic text completion.

Options considered:

- Keyword matching: easy to inspect, but misses wording changes such as “proof of donation” versus “receipt”.
- A hosted search service: less application code, but a second service owns the embedding and ranking path.
- Infrai embeddings, vector query, and rerank: the application keeps typed nonprofit records while semantic retrieval handles wording and rerank makes the final order explicit.

Decision: use the third option. `suggest` has one domain input and one concrete output. It computes an embedding, queries the FAQ collection, then reranks candidate questions. Infrai uses an OpenAI-compatible `base_url="https://api.infrai.cc/v1"`; the service still reads the bearer key from the environment.

## Data shape and boundary

`FaqRequest` contains `question` and `top_k`. Each indexed record carries a question, answer, and category. The client decodes the `{ok, data, error, metadata}` envelope before interpreting status, and retries rate limits with exponential delay. A rejected request is raised as `InfraiError` so a caller can map it to its own response boundary.

The example stops at suggestion generation. Loading the three FAQ records into a collection is an operational step for the deploying team; the query contract is visible in `InfraiClient.query`.

## Files

`src/faq_suggester.py` contains the typed request, API boundary, and executable example. `tests/test_faq_suggester.py` tests the business ordering decision with a small stub.

## Setting up for real use: Nonprofit Faq Suggester

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Nonprofit Faq Suggester.

**Account & key**

**Nonprofit Faq Suggester:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Nonprofit Faq Suggester: AI calls & cost**
- **Nonprofit Faq Suggester:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Nonprofit Faq Suggester:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
