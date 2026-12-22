# StockLab · Voice and analytics

[Mobile screenshot](voice/mobile.png) · [Test output](voice/evidence.txt)

1. Open **Voice** or press **Alt + V**. Try **Compare stores 2 and 7**. Typed questions match supported topics. Inspect the source label and choose **Open view** to see the underlying dashboard. **Read aloud** uses browser speech synthesis if available.
2. For two-way audio use HTTPS or localhost. In **Connect a Vapi account**, enter only a [Vapi public web key](https://dashboard.vapi.ai) restricted to the intended domain. Enable transient assistants for the included configuration or export setup JSON to configure a matching saved assistant and supply its ID. Keep private keys out of the app and repository.
3. Review provider settings and pricing. Confirm audio processing, press **Start call** and grant microphone access. Use Mute or End call. Closing the dialog stops the session and clears the key and visible conversation. The built-in assistant specifies 300 seconds maximum. Saved assistants use their own settings.
4. The app has no embedded credential. Speech goes to Vapi and its providers. Results read through Vapi are also sent. Keep private material out of calls. The included configuration requests no recording, logging or transcript artifacts. Check provider retention separately. An end-of-call message does not prove remote deletion.

The browser validates the inspectDashboard topic and inputs, ignores duplicate call IDs and runs the local calculator. The model selects a tool and may answer general questions. Trust the displayed calculation over free-form speech. The tool cannot place orders or write dashboard records.

## Retail workflow · sections 5.4, 5.5 and 5.6

Choose Store comparison. Set two stores and a trailing 7, 14, 30, 60 or 90 days. Growth compares demand with the equal preceding period. Fill rate uses fulfilled units divided by demand. Zero denominators return unavailable. Compare the chart with the 12-store table, then export it. Open view carries the chosen stores into the comparison and the chosen inventory into a reorder calculation.

The Python API accepts POST /api/compare with {"stores":[2,7],"days":30}. POST /api/ask routes a request such as “Compare stores 2 and 7” to the deterministic calculation. For perishable inventory use POST /api/backtest with {"store":3,"days":30,"under":30,"over":10}. Each decision uses only earlier demand. The empirical 30-day quantile at under/(under + over) is compared with seven-day lag and recorded inventory. Costs equal unit shortage and leftover costs times corresponding quantities. Review daily decisions, total costs, stockout days and fill rates before drawing conclusions. This assumes one-day stock with no carryover or lead time. It is separate from the lead-time reorder policy.

The voice tools use only the single-product simulation. The optional call can access simulation results. Indexed documents and import previews are excluded. Local text retrieval returns excerpts. The separate multi-product ledger is available in the Python service. No live retailer is connected and no order can be placed. Run python -m unittest discover -s tests.

## Verification and deployment

The browser checks covered six example questions at 375 and 1440 pixels. Simulated events covered transcript handling, tool requests, repeated IDs, mute and hang-up. A separate test used the shipping SDK with synthetic audio, intercepted the outgoing web-call request and checked microphone release after a simulated rejection. Real audio quality, provider acceptance, call cost and account permissions remain unverified. No paid call was made.

Run these in a development environment from the project root. The browser tests use loopback ports. The committed bundle is ready to run. Rebuilding it requires Node.js and npm.

~~~sh
python -m pip install playwright pymupdf
python -m playwright install chromium
python voice/test_voice.py
python voice/check_sdk.py
cd voice
npm ci
npm run build -- ../assets/voice.bundle.js
cd ..
python build_browser.py
~~~

For a Vercel static deployment use the project root and the checked-in output directory (dist). The demo has no dependency on a paid account for typed tools. Exclude private data, local databases and API credentials. The local Python service needs a separate runtime. Check the deployment URL, Voice and the example question before promoting it. The workflow under .github runs local checks when hosted on GitHub. A workflow definition alone does not establish a green remote run.
