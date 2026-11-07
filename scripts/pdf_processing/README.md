# Local PDF-to-SVG prototype

This standalone Python tool does not use or change the Next.js app. It runs a local web server bound only to `127.0.0.1`; there are no external scripts, fonts, APIs, uploads or AI calls. PyMuPDF performs all PDF processing. The server processes requests sequentially because PyMuPDF does not support concurrent calls from threads.

## Run in VS Code

1. Open the repository folder in VS Code.
2. Run **Python: Select Interpreter** from the Command Palette and choose `.venv/bin/python` (on Windows: `.venv\Scripts\python.exe`).
3. Put PDFs in `data/input/`. Subfolders and PDFs inside ZIP files are supported, if an Edexcel archive is present. ZIP members are read in memory, without unpacking the archive. Restart the tool after adding files.
4. Open **Terminal → New Terminal** at the repository root and run:

   ```sh
   .venv/bin/python scripts/pdf_processing/extract.py
   ```

   Windows PowerShell:

   ```powershell
   .\.venv\Scripts\python.exe scripts/pdf_processing/extract.py
   ```

5. Open **http://127.0.0.1:8765** in your browser. Choose a paper and page (numbered from 1). Drag a rectangle around the desired question or diagram. Drawing again replaces the selection.
6. Choose PNG resolution (default **300 DPI**, maximum 600), click **Export selection**, then **Open PNG / SVG comparison**. Zoom the comparison in your browser to inspect symbols, labels, curves and dashed lines.
7. Stop the tool with **Ctrl+C** in the terminal. Comparison pages also open directly from disk after stopping the server.

If the port is occupied, run with `--port 8766` and use the printed address. Use the exact `127.0.0.1` address; other Host headers are deliberately rejected. The existing virtual environment already has PyMuPDF and Pillow; no npm packages or web framework are needed. Tested with the project's installed PyMuPDF 2.1.

## Output

Each export creates a unique folder in `data/output/`, containing:

- `crop.pdf`: a new page sized to the selection, with source PDF content placed through a clipping rectangle. No rasterization of vector content.
- `crop.png`: a high-resolution reference rendering with a white background.
- `crop.svg`: PyMuPDF SVG export with text converted to glyph outlines, retaining glyph appearance without requiring the browser to have the original fonts. Text is therefore not selectable/searchable in the SVG. Embedded images remain raster images.
- `comparison.html`: the PNG and SVG at matching display widths, links to all artifacts, and the report.
- `report.json`: source name, page number, selection coordinates, resolution and source-content analysis. The summary is also shown in the selector and terminal.

Coordinates are PDF points (72 per inch) from the top left of the displayed page. Rotation is normalized **in memory**, keeping its appearance; original files are never modified. The extraction function accepts a document, page and rectangle independently of the UI, so future multi-page questions can comprise a list of these regions.

## Fidelity and interpretation

The tool copies PDF graphics rather than tracing or reconstructing them. It uses [`show_pdf_page`](https://pymupdf.readthedocs.io/en/latest/page.html#Page.show_pdf_page) for the clipped PDF and [`get_svg_image(text_as_path=True)`](https://pymupdf.readthedocs.io/en/latest/page.html#Page.get_svg_image) for SVG. PNG resolution does not affect SVG vector detail.

The content report inspects **source** drawing paths, image placements and text spans whose bounding boxes intersect the selection. Counts are approximate: clipping, occlusion and large path bounds can include objects that are not visible in the crop. Outlined source text appears as paths, not text; no OCR is performed. An image-only scan will remain an image inside SVG. Reports indicate the presence of source objects, not a guarantee that a diagram is wholly vector or faithfully converted.

Inspect real papers before adopting the conversion: complex transparency, PDF rendering features and browser SVG rendering can differ. Annotations and form widgets are excluded from preview and exports. Password-protected PDFs are not supported. The crop is **not redaction**: PDF resources can retain material outside the visible selection. Selections above 60 megapixels are rejected to limit memory usage. The prototype loads ZIP PDFs in memory, so very large documents may take time.

## Verification

Run the extraction regression tests (synthetic PDFs created in a temporary directory):

```sh
.venv/bin/python -m unittest discover -s scripts/pdf_processing -p 'test_*.py' -v
```

Tests cover mixed content, SVG glyph outlines, raster-only pages, rotated/cropped pages, invalid selections, PDF/PNG pixel agreement, question detection and incremental review operations. To assess Edexcel-specific fidelity, select a real diagram and compare the rendered output visually; these tests cannot establish that every paper renders identically.

## Automatic extraction and review

Start the same server as above, open **http://127.0.0.1:8765**, select your question paper and click **Extract All Questions**. The selected DPI also applies to automatic exports. Wait for the paper to finish; the browser opens its review page automatically. The server handles one operation at a time, so another tab may wait during an export. Manual rectangle extraction remains available on the start page.

Use **Review previous extraction** to reopen any saved run after restarting the server. A new automatic extraction creates a separate run and does not overwrite corrections.

In the review page:

1. Select a question in the numbered list. Use **Only needs review** to filter warnings. The original page and saved SVG/PNG appear side by side. Use the segment selector for multi-page questions. The PDF and PNG/SVG comparison links open saved artifacts.
2. To correct a boundary, draw a replacement rectangle on the original page, or change Left/Top/Right/Bottom and click **Apply coordinates**. Click **Save & re-export this question**. The preview shows the last saved version until this completes.
3. To attach a continuation, enable **Draw a new segment/question without changing the selected segment**, choose the original page and click **Show page**, draw the rectangle, then click **Add this rectangle as another segment** and save. Remove an unwanted segment with **Remove selected segment**, then save. At least one segment must remain.
4. To combine two question entries, choose the other entry under **Merge into this question from** and click **Merge segments**. The current question keeps its number and ID. Segments are sorted by page and vertical position; overlapping segments are flagged rather than automatically trimmed.
5. To split a combined question on one page, select its segment, enter the new question number and a **Split Y** coordinate, then click **Split question**. The lower half and all later segments become the new question. To split between pages/segments, select the first segment to move and leave Split Y blank. Numbering is never silently shifted; edit question numbers explicitly if needed.
6. To recover a missed question, enable the new-region checkbox, load a page, draw a rectangle, enter **Missing question number**, and click **Create question from current rectangle**. Attach further segments as above. This also works when no questions were detected.
7. Click **Mark visually reviewed** after inspecting the question. This records your review and removes it from the pending-review filter without deleting diagnostics or claiming that the detector was correct. Editing it reopens review. Paper-wide warnings remain visible under **Paper checks and shared instructions**.

Save pending boundary edits before switching questions, merging, splitting, adding a different question or marking reviewed. Reload the review page to discard unsaved drafts. Edits from stale tabs are rejected: reload to obtain the latest revision. Changing the source PDF invalidates editing that run; extract it again instead. The source file must remain available in `data/input/` for original-page previews and corrections.

### Review topic classifications

With the local server running, open **http://127.0.0.1:8765/classifications** or choose **Review topic classifications** from the extractor and pair-review pages. The page loads the classifications in `data/classifications/2023-jan-1h.json`, the approved January 2023 Paper 1H question/mark-scheme assets, and the existing taxonomy. The browser receives the 39 topic labels only; it does not use skill-level taxonomy entries.

Select a question in the left list. Its question SVG and corresponding mark-scheme SVG appear side by side; use the segment selectors and PDF links for multi-page entries. Edit the primary topic, secondary topic checkboxes, difficulty and justification, then choose **Save changes**. Saving always sets the record back to pending. Choose **Approve classification** as a separate action after saving. The progress counter updates as approvals are saved, and approval advances to the next pending question. Changes are written atomically to the classification JSON; no database or external service is used.

The reviewer validates topic IDs against `data/taxonomy/4ma1.json` and refuses invalid IDs, duplicate secondary topics, primary/secondary duplication and ratings outside 1–5. To verify persistence and edit/approval behavior, run:

```sh
.venv/bin/python -m unittest discover -s scripts/pdf_processing -p 'test_classification_review.py' -v
```

### Detection approach

`detection.py` combines several independent cues:

- The first substantive text span, its font weight and size, and its position near a learned left-hand question-number gutter.
- Number order and a separate scan for explicit **Total for Question N is M marks** lines. Those lines establish the end and marks when unambiguous.
- Page geometry, known printing furniture, repeated marginal text, barcode fonts and outer page frames. Full-width body crops retain diagrams, tables, answer areas and question-specific instructions without redrawing them.
- Small nearby formula components above the number baseline, so superscripts and fractions are not cropped off.
- Continuation segments through intervening pages until the matching total or next question. All multi-page results are flagged for inspection, including continuations that contain mostly working space.

Unknown totals, ambiguous starts/ends, sequence gaps, duplicate numbers, region overlap, apparently empty regions, crop-crossing objects, unassigned body content, and included printing furniture are reported. The review page outlines unassigned-content evidence in orange. Shared instructions before question 1 are retained as text in the manifest, rather than partly included in the first crop. Cover and formula-sheet pages are not extracted as questions.

The default body margins are an **Edexcel layout heuristic**, refined where an outer frame or repeated header is found. This is not a universal document parser. Scanned/image-only papers, outlined question-number glyphs, unfamiliar columns, unusual typography, diagrams outside the body, and missing or differently worded total lines need manual review. There is no OCR or external AI. Bounding-box checks cannot prove complete visual coverage; clipped/hidden objects, large path bounds and final-page separator rules can produce false positives. Confidence values are heuristic scores, **not calibrated probabilities**.

### Files and metadata

Automatic runs are stored at:

```text
data/output/papers/<filename>-<source-hash>/<timestamp>-<run-id>/
  manifest.json
  layout.json
  questions/<unique-question-id>/page-<number>-<export-id>/
    crop.svg
    crop.png
    crop.pdf
    comparison.html
    report.json
  history/revision-0001.json   # created when a review is saved
```

Each question has a stable ID within its run, its original number, explicit total marks (or null), original pages, ordered segments with PDF-point bounding boxes and relative artifact paths, confidence, diagnostics and review state. The root contains the original PDF filename, source SHA-256, series/year and paper code/variant, with null values where unknown. These root source fields apply to every question. ZIP member filenames are preserved separately from the archive label. Dates come from the filename or cover, not the copyright date. A cover reference such as `4MA1/1H` takes precedence over an ambiguous filename suffix.

`layout.json` caches geometry for validation of corrections. `papers.py` handles manifests, source identity, revision history and incremental exports; `extract.py` still owns faithful region extraction and HTTP routing. Only affected questions get new artifacts on an edit; prior artifacts and manifest revisions remain on disk for recovery. There is no database. These modules leave room for future mark-scheme matching and topic-classification metadata.

### January 2023 first-case results

The local `Edexcel_iGCSE-Mathematics-A_paper-1H1_2023-Jan_QP.pdf` identifies itself as **4MA1/1H**, January 2023. The initial automated run produces:

| Check | Result |
| --- | --- |
| Questions detected | 24 (1–24) |
| Questions successfully exported | 24 |
| Page segments | 32 |
| Questions flagged for review | 8 |
| Multi-page questions | 8, 15, 16, 20, 21, 22, 23, 24 |
| Explicit question marks | 100 total, matching the cover |

There is also an unassigned horizontal rule below Q24 on page 31, near the paper-total notice. It is kept as an exclusion warning for visual review rather than silently classified away. The eight continuation questions are flagged deliberately even where matching total lines provide strong evidence. Counts describe the initial automatic result; manual edits and review acknowledgements can change them.

The regression suite checks synthetic distractors, same-page question splits, multi-page continuation, unknown totals, missing/duplicate numbers, overlapping/empty/cut regions, saved artifacts, correction history, incremental exports and stale edits. When the real January 2023 input is present, it additionally checks the 24-question map, eight known multi-page groupings, total marks, and formula-start bounds. That local-file test is skipped if the PDF is absent; no copyrighted paper is copied into the test suite.

Browser smoke checks cover one-click extraction, original-page/SVG previews, dragging a rectangle, saving a changed boundary, splitting a continuation and merging it back while leaving another question's artifact paths unchanged. **These checks do not establish full extraction accuracy.** Open the actual saved review page and inspect the diagrams, symbols, instructions and boundaries before using the output as a question bank.
