# Custom Past Papers

The P1 module links to `/papers`. Students choose Easy, Normal or Hard; unseen or previously attempted questions; and compact questions or questions with working space. The server generates a fixed specification. Browser-side `pdf-lib` creates independent A4 question-paper and mark-scheme PDFs. Signed-in papers save automatically and appear under My Past Papers on the existing profile, with editable integer raw scores and derived percentages. Anonymous generation makes no Firestore calls and downloads must be retained before leaving the page.

## Selection and history

`lib/papers/selection.mjs` contains the deterministic, module-configured selection engine. A seeded knapsack beam retains 12 alternatives per (mark total, question count). Acceptable papers have 8–13 intact questions, all five P1 areas, at least six primary topics, at most two questions per primary topic and three per source paper. Mark error is the first final ranking criterion; topic/difficulty fit and question count follow. Exact 75 is preferred; only 72–78 is accepted. The bounded beam is a practical optimisation, not an exhaustive mathematical proof of the global optimum. It fails with an explanation rather than relaxing history or balance constraints.

P1 configuration lives in `data/papers/p1-v1.json`. Further modules can supply their own approved assets, taxonomy weights, marks target and constraints; the endpoint currently accepts only `wma11`.

Previously attempted mode requires 20 valid P1 attempts spanning six topics and four areas. The threshold is configurable in the preparation script/catalogue. Attempts on questions unsuitable for print still count toward history coverage. Valid below-full-mark results correspond to the existing red/yellow progress categories; full-mark questions are excluded. Unseen mode excludes every recorded attempted ID. A saved generated paper does not itself mark its individual questions as attempted. Aggregate paper scores do not alter individual-question progress.

## Difficulty methodology

Existing `difficulty` numbers are not used: no reproducible rationale accompanies them. `scripts/prepare_paper_assets.py::classify` records a versioned **heuristic estimate**, not an official examiner or psychometric rating. It scores observable textual/structural signals:

- Justification/proof requests and dependent steps such as “hence”, each capped at two signals.
- Modelling/optimisation language, parameters, and graphical interpretation, one point each.
- Connections to secondary topics, capped at two, and three or more labelled parts, one point.

Scores 0–1 are accessible, 2–3 intermediate, and 4+ demanding. Mark values and original question positions are not classification inputs. The catalogue stores the score and evidence for every question. This lexical method can miss implicit mathematical complexity; teacher moderation is recommended before describing the estimates as calibrated difficulty ratings.

Normal's target mix and area mark weights are measured from the complete 75-mark source examinations represented by the published bank, including questions subsequently excluded for print layout. Normal includes all three tiers, not just intermediate questions. Easy targets 55/35/10%; Hard targets 10/35/55%. Acceptance requires at least 40% of the requested extreme tier; Hard also includes a demanding question worth at least ten marks. The live UI calls these estimated practice levels.

## Artwork and safe renumbering

`npm run prepare:papers` is an offline maintenance step requiring the existing local extraction manifests/PDFs, PyMuPDF and NumPy. It verifies the existing clean-source registry, approved original/compact SVG dimensions and hashes, and reviewed question-extraction PDF hashes. It checks linked scheme totals and rejects inconsistent cross-question references. It does not modify the existing source-quality registry, original PDFs, SVGs or browsing index.

The preparer redacts the original top-level bold question-number glyphs, Q-number furniture and total labels in an in-memory PDF. Mathematical expressions, diagrams and multipart labels stay intact. It uses the existing content-band detection with protected vector diagrams. In schemes, the detector requires the actual Question/Number table header and removes its first question label; it never treats ordinary left-margin formula coefficients as question numbers. Continuation headings and source page-number furniture are removed. All linked scheme segments, examiner notes and alternative methods are retained.

The renderer inserts consecutive Question 1…N headings from the same immutable mapping in both documents. The preparation report retains exact removed-label rectangles, source PDF hashes and multipart-label evidence. Ambiguous anchors, oversized unbreakable content and references to original page numbers are excluded rather than guessed. The final catalogue has **171 eligible questions and 30 exclusions**, with per-question reasons in its `excluded` array. In particular, `wma11-2023-june-01-q07` references Question 8 in its scheme and needs manual linkage review.

Prepared grayscale PNGs are rendered at 216 dpi from the PDFs. This handles complex vectors and embedded imagery without browser SVG conversion. They are small immutable files named by SHA-256 under `public/paper-assets/v1`. Downloads verify those hashes. The page renderer preserves aspect ratio, keeps diagrams whole, keeps a question together when it fits and allocates working space proportional to marks. Formula artwork is rasterized rather than searchable/accessibly typeset text. PDF headings and metadata are text.

`prebuild` runs `scripts/verify-paper-assets.mjs`, verifying source/print digests and current approvals. Runtime eligibility checks the current approval registry and publication metadata against the preparation snapshot. Removing approval removes a question from new generation. Do not bypass the prebuild command when deploying. Preparation is not a substitute for human source approval.

## Persistence and security

`POST /api/papers` accepts configuration and a UUID v4 idempotency key; it ignores client-supplied UID, selection, totals, dates and scores. A Firebase ID token is verified server-side, including revocation, and the verified UID determines every Firestore path. Progress is loaded once for generation. A create-only write makes retries return the existing paper without duplicate records.

Records live at `users/{verifiedUid}/papers/{paperId}` in the existing database. They include owner, qualification/module, difficulty/history/format, generation date, seed, ordered IDs, original/new numbering, marks, total, score, schema/catalogue/renderer versions and immutable artwork references. `PATCH /api/papers/{id}` validates integer scores against the stored total and updates only `score` transactionally. Percentage is derived, and no grade is assigned.

Firestore rules allow owner reads and deny all client writes to paper records. The verified-token server performs creation and score updates with the Admin SDK. Existing progress rules are unchanged. History uses pages of 20 with a date/document-ID cursor; no extra database or artwork storage is introduced. The UI remounts private state when accounts change. Responses are private/no-store.

Keep `pdf-v1.mjs` and every published content-addressed image available for the lifetime of saved v1 papers. Changes to layout require a new renderer version and dispatch support for old versions. Changing the generator cannot change saved selections or artwork. Do not garbage-collect released assets merely because a new catalogue stops selecting them. Source revocations may require an explicit future policy for historic downloads; this implementation preserves already-saved papers.

## Deployment configuration (not deployed by this task)

Use the existing Firebase project. Configure a **server-only** `FIREBASE_SERVICE_ACCOUNT_JSON`, or Application Default Credentials/`GOOGLE_APPLICATION_CREDENTIALS`, with the necessary Firebase Auth verification and Firestore access. Never prefix administrator credentials with `NEXT_PUBLIC_`, put them in the repository, or expose them in browser code. Public web-app Firebase settings remain unchanged. The server credential must belong to the configured project.

Deploy the updated Firestore rules with the application when release is approved. No composite index is needed for the single-collection generatedAt/document-ID ordering. Anonymous generation works without administrator credentials; authenticated saving/listing/scoring requires them. Production setup was not changed here.

Vercel serves image files statically; functions only return small specifications and never load/render full SVG banks or PDFs. Generation uses bounded CPU work (roughly 1–2 seconds locally), with a 30-second function limit. PDFs are assembled in the browser from sequentially fetched selected images, avoiding function response-size and memory limits. Typical sample question PDFs are under 1 MB, and schemes are roughly 3–5 MB. Existing infrastructure is reused; no paid service was added.

Local emulators may use optional `NEXT_PUBLIC_FIREBASE_AUTH_EMULATOR_PORT` and `NEXT_PUBLIC_FIREBASE_FIRESTORE_EMULATOR_PORT` (defaults 9099/8080). Set matching server `FIREBASE_AUTH_EMULATOR_HOST`/`FIRESTORE_EMULATOR_HOST`, localhost hosts, a `demo-` project and development mode. Test helpers respect the emulator addresses supplied by Firebase CLI. Production rejects emulator configuration.

## Review artifacts and validation

`node scripts/example-papers.mjs` writes Easy, Normal and Hard examples, matching schemes, compact variants, frozen specifications and layout manifests into `artifacts/papers`. All example papers target exactly 75 marks. `artifacts/papers/README.md` links the PDFs.

Completed before the user's request to stop testing:

- 12 new selection, PDF, immutable-specification, validation and service tests passed.
- Six Firebase emulator tests passed, covering existing authentication/progress plus verified identity, paper ownership, denied client writes, score edits, idempotency and cursor pagination.
- 18 existing JavaScript regression tests passed, including all 927 source-quality approvals.
- 31 Python tests passed, including four new safe-redaction/classification tests.
- ESLint and TypeScript checks passed; the production build passed using webpack. Turbopack encountered an environment-specific process/port-binding failure.
- Production-browser anonymous generation, duplicate-click handling, independent PDF downloads, mobile/desktop overflow and P1/IGCSE topic browsing passed with no browser exceptions.
- Easy/Normal/Hard question and scheme PDFs were visually reviewed across full contact sheets, with detailed scheme pages inspected. That review led to safer scheme anchor detection, fewer empty continuation pages, source-footer cleanup and exclusion of invalid source-page references.

No further tests were run after the user requested a quick wrap-up. The final source-footer/page-reference refinements, corresponding final 171-question asset catalogue and optional client emulator-port configuration were not covered by a subsequent full test/build/browser pass. The final example files were regenerated. The signed-in browser journey was not completed; authenticated backend and Firestore behaviour were exercised in the emulator tests. Teacher review of difficulty estimates and manual resolution of the 30 excluded questions remain follow-up work. No production deployment was performed.
