# 4MA1 Maths Bank

A local Next.js question bank for topic-based Edexcel International GCSE Mathematics A practice. The dataset contains the approved January 2023 Paper 1H questions plus automatically validated Paper 1 and Paper 2 questions from additional 4MA1 sittings.

## Run the website

```bash
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000), choose an available topic, attempt its question, then reveal the official mark scheme or request another question. Questions are included under both their primary and secondary topic assignments.

## Set up the local Python processing environment

The PDF-processing tools use the dependencies pinned in `scripts/requirements.txt`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
```

## Refresh the approved question dataset

When extraction, mark-scheme pairing or classification data changes, run the local importer from the repository root:

```bash
.venv/bin/python scripts/import_approved_questions.py
```

The importer reads classification JSON and linked extraction manifests, verifies extraction/pair/classification approval or the bulk pipeline's explicit automatic-validation stamp, then writes `data/website/question-index.json` and copies the selected SVGs into `public/question-bank/assets/`. It does not alter original PDFs, taxonomy or question content. Incomplete or uncertain records are skipped.

## Bulk-import an archive of exam PDFs

Put a ZIP of 4MA1 Paper 1 or Paper 2 question papers and mark schemes in `data/input/`, then run:

```bash
npm run bulk:import
```

The local runner safely extracts PDFs into `data/input/bulk_archive/`, groups question papers and mark schemes by sitting and filename variant, then confirms paper identity from the PDFs' qualification, tier, dates, publication codes or shared paper references. It runs the existing question and mark-scheme extraction pipeline, applies the in-repository topic classifications for 1H, regional 1HR, 2H and regional 2HR archive papers, validates assets and marks, and imports passing records. No API or network service is used.

Processing checkpoints and exclusions are saved after each paper in `data/output/bulk-import-report.json`. Re-running `npm run bulk:import` resumes completed work. Use `.venv/bin/python scripts/bulk_import_4ma1.py --summary` to display the report. Records with uncertain identity, missing sequence content, mark discrepancies or crop/table warnings are excluded and listed with reasons. They are not changed to manually approved. The existing January 2023 paper is recognized by its source hash and kept intact.

The current question index contains 726 records across the available paper/variant sittings. It contains question IDs, exam metadata and classification metadata, but no question wording or diagrams. The `1H`, `1HR`, `2H` and `2HR` variants remain separate.

The `2H1` archive contributed 129 questions from seven of its 13 sittings. November 2020 was excluded for conflicting internal sitting dates; June 2019 and June 2021 were excluded for duplicate question detections; January 2019, January 2023 and November 2023 had no records pass validation. All exclusions are retained in the report. The `2H2` archive contributed 143 regional `2HR` questions from eight of its 10 sittings. January 2019 had no records pass validation; November 2020 was excluded for uncertain paper identity. Its 101 excluded records and their reasons remain in the report.

The Python importer is an explicit local maintenance step. The generated question and mark-scheme SVGs are not included in Git because they reproduce copyrighted examination content. A website deployment needs those locally generated assets available to its build/deployment process.

## Exam assets and repository scope

This repository intentionally excludes downloaded Pearson question papers and mark schemes, ZIP archives, extracted PDF/SVG/PNG crops, and the generated public question SVGs. `.gitignore` keeps these files local under `data/input/`, `data/output/` and `public/question-bank/`; it does not delete or move them. The machine holding the source assets can continue regenerating the question bank from those files.

To reconstruct the question dataset in a fresh checkout, first place the legally held source PDFs or ZIP archives in `data/input/`, then run the bulk pipeline, importer and compact display generator:

```bash
npm run bulk:import
.venv/bin/python scripts/import_approved_questions.py
.venv/bin/python scripts/compact_question_display.py
```

The taxonomy JSON and classification metadata are versioned under `data/taxonomy/` and `data/classifications/`. Extraction manifests and generated display art are local working data and must be recreated by the pipeline. Compact SVGs are derived from, and never replace, the original extracted question SVGs.

To refresh only the existing local IAL P1 bank, without downloading, extracting or classifying papers, run:

```bash
.venv/bin/python scripts/compact_question_display.py --ial-p1
```

This updates `data/output/ial-p1/assets/*/compact.svg`, the local P1 index and `data/output/ial-p1/compact-display-report.json`. It removes answer-line text from in-memory PDF copies, crops exam furniture, and stacks content bands while preserving diagrams, grids and any handwritten mathematics in the source. Original extracted PDFs/SVGs and the IGCSE bank remain untouched. P1 assets stay outside `public/` and are served only through the existing localhost-only route.

## Tests and validation

```bash
npm run test:question-bank
npm run test:question-import
.venv/bin/python scripts/validate_2023_jan_1h_classifications.py
.venv/bin/python -m unittest discover -s scripts/pdf_processing -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s scripts -p 'test_*.py' -v
```

The first test command covers topic filtering, secondary-topic inclusion, no-repeat random cycles, empty/single-question topics and responsive SVG sizing. The importer tests check approval filtering, SVG validity and correct question/mark-scheme pairing.

For a production build:

```bash
npm run build
```
