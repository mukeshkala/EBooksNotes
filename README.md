# EBooks Notes Pipeline

This repository provides a resumable CLI for preparing books for OCR and downstream summarization. Each command writes its output to disk and will skip work if the target already exists unless you pass `--force`.

## Commands

Run the CLI with `python -m src.pipeline <command> [options]`.

| Command | Purpose |
| --- | --- |
| `split` | Produce a local manifest for pages before uploading to Document AI. |
| `ocr-submit` | Record Document AI submission metadata using the split manifest. |
| `parse` | Convert OCR text into structured pages. |
| `clean` | Normalize whitespace in parsed pages. |
| `chunk` | Chunk cleaned text into bite-sized segments. |
| `summarize` | Generate a lightweight summary from chunks. |
| `all` | Run `parse → clean → chunk → summarize` in one go. |

### Common flags

- `--force`: Regenerate the output even if the destination file is present.
- `--chunk-size`: Approximate character budget per chunk (default: 1200).
- `--summary-words`: Maximum words from each chunk to include in summaries (default: 40).

## Pilot 1 book walkthrough

Below is an end-to-end example using a hypothetical Pilot 1 book PDF stored at `data/pilot1/book.pdf`. Adjust the paths if your files live elsewhere.

1. **Split locally (optional)**
   ```bash
   python -m src.pipeline split \
     --input data/pilot1/book.pdf \
     --output artifacts/pilot1/split_manifest.json \
     --page-count 240
   ```

2. **Submit to Document AI (metadata placeholder)**
   ```bash
   python -m src.pipeline ocr-submit \
     --manifest artifacts/pilot1/split_manifest.json \
     --output artifacts/pilot1/ocr_job.json
   ```

3. **Parse OCR output**

   Assume Document AI produced a raw text export at `data/pilot1/ocr_output.txt` (pages separated by form feeds). Parse it into JSON:
   ```bash
   python -m src.pipeline parse \
     --input data/pilot1/ocr_output.txt \
     --output artifacts/pilot1/parsed.json
   ```

4. **Clean whitespace**
   ```bash
   python -m src.pipeline clean \
     --input artifacts/pilot1/parsed.json \
     --output artifacts/pilot1/clean.json
   ```

5. **Chunk the cleaned text**
   ```bash
   python -m src.pipeline chunk \
     --input artifacts/pilot1/clean.json \
     --output artifacts/pilot1/chunks.json \
     --chunk-size 1200
   ```

6. **Summarize the chunks**
   ```bash
   python -m src.pipeline summarize \
     --input artifacts/pilot1/chunks.json \
     --output artifacts/pilot1/summary.md \
     --summary-words 50
   ```

7. **Run everything after OCR in one shot**
   ```bash
   python -m src.pipeline all \
     --input data/pilot1/ocr_output.txt \
     --workdir artifacts/pilot1 \
     --chunk-size 1200 \
     --summary-words 50
   ```

### Resumability tips

- If an output already exists, the corresponding step logs that it is skipping the work. Pass `--force` to regenerate.
- The `all` command respects the same resumable behavior for each internal step.

## Development

Requires Python 3.11+ (standard library only). No additional dependencies are needed to run the CLI.
