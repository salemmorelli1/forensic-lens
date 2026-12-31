# Forensic Lens

**Can an unchanged file still need review?** Two summaries in this case have the expected SHA-256 and complete custody logs. Both depend on the same changed source. This offline Python tool shows the difference between measuring file bytes and establishing where an observation came from.

[Open the investigation guide](docs/WALKTHROUGH.md) · [Review the verification rules](docs/METHODS.md) · [Read the synthetic case brief](sample-report/brief.txt)

![Synthetic evidence review with separate integrity, custody and source findings](docs/review.png)

## Start in one minute

Download and extract the project. Open `sample-report/index.html` in a browser for the completed exercise. Select **E-105-03**, follow its source links and open **Chain of custody**. The report runs locally with no web server. The sample files contain fictional release checks.

For a fresh run, open **Git Bash** in the extracted folder containing `verify.sh`. Use Python 3.11 or later. No package installation or administrator privileges are needed.

```bash
bash verify.sh
```

The launcher runs the tests, replays the exercise, then seals, hands off and verifies two example files. Each launch creates a new directory under `runs/`. Open the two `index.html` paths printed at the end. The script finishes and returns the prompt.

## Results from the bundled case

| Primary finding | Files | What to review |
| --- | ---: | --- |
| Changed | 3 | A trailing newline was introduced after sealing. |
| Missing | 1 | The inventory lists E-108-02, but the file is absent. |
| Custody issue | 4 | Two history files are absent and two final event digests differ from their recorded heads. |
| Source hold | 2 | E-105-02 and E-105-03 depend on E-105-01. Both pass their own direct checks. |
| Cleared | 25 | 19 declared origins and 6 derivatives passed every applicable check. |

Of 35 listed files, **31 match by content**, 27 pass both direct checks and 25 also have a clear source path. Ten records need review. These are seeded exercise results. They give no estimate of accuracy on other cases. A release record can faithfully contain a failed test result and still clear the integrity checks.

## Audit a controlled copy

Use only a stationary, local working copy you own or have explicit permission to examine. Keep the project, outputs and parent map outside that folder. Do not use original media, operational records, shared drives or cloud placeholders. Use aliases for custodians.

Run this **Git Bash** example in the project folder. It creates a new practice session and captures the printed receipt digests in shell variables. The commands operate on the two synthetic files in `example/`.

```bash
mkdir -p runs
lab=$(mktemp -d runs/practice.XXXXXXXX)
first=$(python -m forensic_lens seal example --case FL-002 --actor Lab-A \
  --parents example-parents.json --out "$lab/first.json" | tr -d '\r')
echo "$first"
second=$(python -m forensic_lens transfer example --actor Lab-A --to Lab-B \
  --receipt "$lab/first.json" --pin "$first" --out "$lab/second.json" | tr -d '\r')
echo "$second"
python -m forensic_lens audit example --receipt "$lab/second.json" \
  --pin "$second" --out "$lab/audit"
```

For your own practice case, replace `example` with the quoted path to the working copy in every command. Omit `--parents example-parents.json` unless you have a matching map of relative child paths to their direct parents. The **transfer** step is optional. Use the first receipt and its pin if custody stays with the original holder.

**Keep each checkpoint in an independently protected record** with the case ID and receipt sequence. On a later audit, supply the checkpoint for the intended version. Recomputing the expected value from the very receipt under review defeats this comparison. Shell variables are only a convenience in the example.

## Report bundle

| Output | Use |
| --- | --- |
| `index.html` | Filter findings, inspect source paths, expand custody events, compare a local file up to 32 MiB, export JSON or print a brief. |
| `report.json` | Read the complete machine-readable results, reference, event history and duplicate groups. |
| `brief.txt` | Review exceptions and their actual and expected hashes without a browser. |
| `SHA256SUMS.txt` | Check the three generated files from the report directory with `sha256sum -c SHA256SUMS.txt`. |

A folder audit returns **0** for a clear case, **1** when a report needs review and **2** when it cannot safely finish. The synthetic `demo` command returns 0 when it reproduces the expected findings. Existing output paths are refused to preserve earlier results.

## What the checks establish

The tool compares file contents, validates recorded custody events, and propagates holds through declared source links. A user-supplied actor label is an assertion. Neither a hash nor a timestamp proves who held the file, why it changed, or whether the file was trustworthy before sealing. This project provides an educational verification workflow. It makes no certification or legal-admissibility claim.

Keep real receipts and reports private. Relative names, hashes, times, case IDs and custodian aliases can disclose information. Only publish the synthetic example. See [Methods and limits](docs/METHODS.md) for the trust assumptions, file handling constraints and references.

## Engineering

The Python runtime uses the standard library. The interactive report uses embedded HTML, CSS, SVG and JavaScript. The tests use `unittest`. The included GitHub Actions workflow runs the Bash launcher on Linux and Windows for Python 3.11, 3.12 and 3.13. The source tree runs directly, and a wheel can also be built from `pyproject.toml`.

```bash
python -m unittest discover -s tests -v
python -m forensic_lens --help
```
