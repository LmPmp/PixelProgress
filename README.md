# Pixel Progress

Pixel Progress is an Edexcel maths revision website. Students practise real past-paper questions topic by topic, check their answers against the official mark schemes, and track their progress. For International A Level units they can also generate custom full-length practice papers.

It is a Next.js app backed by Firebase Authentication and Cloud Firestore. The question bank is built offline by a local Python pipeline that extracts questions and mark schemes from Pearson PDFs.

## What's included

| Course | Unit | Published questions | Practice | Progress | Paper builder |
| --- | --- | --- | --- | --- | --- |
| International GCSE Mathematics A (4MA1) | Papers 1H/1HR, 2H/2HR | 726 | ✓ | ✓ | – |
| International A Level Mathematics | Pure 1 (WMA11) | 201 | ✓ | ✓ | ✓ |
| International A Level Mathematics | Statistics 1 (WST01) | 71 | ✓ | ✓ | ✓ |

## Features

- **Topic practice:** pick a topic from the specification and get past-paper questions without repeats until all have been seen. Then reveal the mark scheme. A question appears under its primary topic and any secondary topics.
- **Accounts and progress:** sign in with email/password or Google. Students record the mark they scored on each question. Progress is grouped by topic and area, and only the signed-in student can read or write it.
- **Custom past papers (IAL):** choose Easy, Normal or Hard, unseen or previously attempted questions, and compact or working-space layouts. The server picks a balanced 75-mark paper. The browser builds the question paper and mark scheme as PDFs, and signed-in students can save scores in their paper history.
- **Admin dashboard:** read-only view of each student's progress, grouped by course and unit. Only accounts with the Firebase `admin` custom claim can use it.
- **Pixel-art look:** layered day and night backgrounds with light and dark themes.

## Project layout

```
app/                 Next.js routes: /igcse, /ial (P1, S1, papers), /profile, /admin, /api
components/          Shared UI (question viewer, paper generator, progress views)
lib/                 Qualification config, Firebase client/admin, paper selection and PDF code
data/taxonomy/       Topic/area taxonomies per unit (versioned)
data/classifications/  Topic and difficulty classification of every question (versioned)
data/website/        Generated question indexes the site reads
data/papers/         Paper-builder catalogues (p1-v1.json, s1-v1.json)
public/question-bank/  Question and mark-scheme SVGs served to the site
scripts/             Python extraction/import pipeline and Node maintenance scripts
tests/               Node test suites (bank, progress, papers, Firestore rules)
docs/                Detailed design notes
```

Source PDFs, ZIP archives and intermediate extraction output stay local under `data/input/` and `data/output/`, and Git ignores them.

## Getting started

Requires Node.js and, for the question pipeline only, Python 3.

```bash
npm ci
cp .env.example .env.local   # fill in the NEXT_PUBLIC_FIREBASE_* values
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The question bank works without Firebase configuration. Account features show a temporarily-unavailable message until it is set up. See [docs/ACCOUNTS-AND-PROGRESS.md](docs/ACCOUNTS-AND-PROGRESS.md) for Firebase setup, the Firestore rules and the security model.

Production build (verifies paper assets first):

```bash
npm run build
```

## Maintaining the question bank

Set up the Python environment once:

```bash
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
```

Common tasks:

| Task | Command |
| --- | --- |
| Bulk-import a ZIP of 4MA1 papers from `data/input/` | `npm run bulk:import` |
| Rebuild the IGCSE index from approved records | `npm run import:questions` |
| Regenerate compact question SVGs | `.venv/bin/python scripts/compact_question_display.py` |
| Import / validate IAL Pure 1 | `npm run import:p1` · `npm run validate:p1` |
| Rebuild paper-builder catalogues | `npm run prepare:papers` |
| Publish maximum marks to Firestore after bank changes | `npm run sync:progress-catalog -- PROJECT_ID` |

The importers only publish records whose extraction, mark-scheme pairing and classification were approved or passed automatic validation. Anything uncertain is skipped and listed with a reason in the report under `data/output/`. Re-running the bulk import resumes from its checkpoints. The PDF review tooling is described in [scripts/pdf_processing/README.md](scripts/pdf_processing/README.md).

Saving a mark fails closed if `questionCatalog` in Firestore has no maximum for that question. Re-run `sync:progress-catalog` whenever published questions change.

## Tests

```bash
npm run test:question-bank     # topic filtering, no-repeat cycles, SVG sizing
npm run test:progress          # progress grouping and validation
npm run test:papers            # paper selection and PDF generation
npm run test:p1                # P1 pipeline and progress
npm run test:question-import   # importer approval filtering and pairing
npm run test:security          # Firestore rules, auth and paper APIs (Firebase emulators)
npm run lint
```

## Further reading

- [docs/ACCOUNTS-AND-PROGRESS.md](docs/ACCOUNTS-AND-PROGRESS.md): Firebase setup, data model and security
- [docs/CUSTOM-PAST-PAPERS.md](docs/CUSTOM-PAST-PAPERS.md): paper selection algorithm and difficulty method
- [docs/LAYERED-BACKGROUNDS.md](docs/LAYERED-BACKGROUNDS.md): background artwork layering

## Content notice

The questions and mark schemes come from Pearson Edexcel past papers. Original PDFs are kept out of the repository. Only source material you are legally entitled to use should be put in `data/input/`.
