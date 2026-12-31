# Investigate a changed source

## Open the synthetic exercise

In the extracted project, open `sample-report/index.html`. The HTML report also works by itself. Use **Needs review** to focus on exceptions. **All files** includes the 25 clear records.

### 1. Follow a dependency

Start with **E-105-01**. The reference digest starts with `c242d91f` and the measured digest starts with `6c792b7b`. Its original custody log still matches the reference. The training generator added a newline after sealing.

Choose **E-105-03** on the provenance diagram. Its own bytes and custody match. It cites **E-105-02**, which derives from **E-105-01**. Review the source before relying on either summary. A third report of the same observation does not create a third independent source.

### 2. Check a copy from your computer

Select **All files**, search for **E-101-01**, then select **Check a local copy**. Choose `forensic_lens/fixtures_data/records/E-101-01.json`. Expect a match. Try the neighboring `E-101-02.json` with the same selection. Expect a different digest.

The browser uses Web Crypto on the one file you choose, up to 32 MiB. It keeps the comparison separate from the saved findings. If the browser restricts local cryptographic operations, use the command-line workflow.

### 3. Inspect a custody failure

Select **Custody issues** and open **E-104-04**. The file matches. Its final event time changed after the custody head was committed. The log fails the head check. **E-103-01** shows a different problem. Its custody file is absent.

Select **Missing** and inspect **E-108-02**. The manifest still contains an expected digest. The lack of observed bytes is recorded as missing.

### 4. Preserve a review record

**Export JSON** downloads the full underlying audit for all files. **Print report** opens the print dialog for the exception brief. Use the browser’s PDF destination to save it. Search terms, filters and ad hoc browser checks never change either export.

## Rehearse a new case

Use this block from the project folder in Windows Git Bash or Bash on Linux. It makes a disposable copy under `runs/`. Only that copy is modified. The bundled example remains intact.

```bash
(
  set -euo pipefail
  mkdir -p runs
  lab=$(mktemp -d runs/rehearsal.XXXXXXXX)
  cp -R example "$lab/copy"
  pin=$(python -m forensic_lens seal "$lab/copy" --case LAB-009 \
    --actor Intake --parents example-parents.json --out "$lab/receipt.json" | tr -d '\r')
  printf '\n' >> "$lab/copy/source.txt"
  printf 'Extra observation\n' > "$lab/copy/extra.txt"
  result=0
  python -m forensic_lens audit "$lab/copy" --receipt "$lab/receipt.json" \
    --pin "$pin" --out "$lab/findings" || result=$?
  test "$result" -eq 1
  cat "$lab/findings/brief.txt"
)
```

Expect three findings. The source changed, the derivative is held, and the extra file has no receipt entry. The audit returns 1 because the exercise intentionally creates findings.

## When a command stops

| Symptom | Response |
| --- | --- |
| `No such file or directory` for the script | Extract the ZIP first. In File Explorer, open the directory showing `verify.sh` and choose **Open Git Bash here**. |
| Python version warning | Run `python --version` or `py -3 --version`. The launcher accepts Python 3.11 or newer. |
| Existing output | Use a new filename or new run directory. Keep prior outputs intact. |
| Unsupported path or reparse point | Use an ordinary local, non-synced training folder. Avoid modifying the original evidence. |
| Receipt checkpoint mismatch | Stop relying on the comparison. Confirm the expected version and digest from your independent record. |
| Incorrect actor or unexpected time order | Check the current holder and system clock. Preserve the earlier receipts and document any discrepancy. |
