# ClinVault · Three-minute recording guide

The short captioned walkthrough uses the live local interface and recorded lab checks. This script is an alternative for a narrated take. Three minutes is a target, not a contest rule.

## Before recording

- Follow README setup. Use a private workspace on the official synthetic download.
- Run the commands below in PowerShell. Check exit codes and both membership flags before filming. Restart the server after publishing.
- Use a 1440-pixel browser window, close unrelated tabs, disable notifications and record the application only. Hide terminal prompts, paths, bookmarks and downloads.
- Confirm the official answer, fresh Defense Lab timestamp and checksum. Never open a CSV, warehouse, key, ledger or private audit log on screen. Use the displayed results if timings change. Stop if verification fails.

```powershell
$py = ".\.venv\Scripts\python.exe"
$data = "..\coherent-clinical-data-csv"
& $py -m clinic run --data $data --create-key
& $py -m clinic verify --data $data
& $py -m clinic demo --data $data
& $py -m clinic serve
```

### 0:00–0:20 · Overview

**Action** Open http://127.0.0.1:8000/ and point to the source distribution and research question.

> Can we answer a clinical question without giving researchers access to individual records? ClinVault takes four synthetic files, checks each record and returns a patient count only when the privacy policy allows it. Let’s follow one question from the files to the answer.

### 0:20–0:45 · Data Quality

**Action** Select Data Quality. Trace the observations row across the table. Point to inferred corrections.

> There are 1,891,032 source records. Of the observations, 1,249 were duplicates. The remaining 1,479,160 were retained. Every removal has a record number and a reason in the private audit log. A row can trigger several corrections. We distinguish inferred units from conversions because the original label may be unreliable.

### 0:45–1:20 · Research Studio

**Action** Open Research Studio. Clear the form, load the official question, point to minimum age, operator and timing, then execute. Show the released result.

> We want patients with type 2 diabetes who were adults when they first started metformin. A diagnosis on any date qualifies. We take the earliest start and calculate completed years on that day. Eighteen counts. We require an HbA1c strictly above 5.7 percent on a later calendar day. Exactly 5.7 and same-day tests are excluded. The engine counts each person once. On this download the result is 66.

### 1:20–1:45 · Verification

**Action** Select Verification. Show the two calculations, agreement and date-shift rows.

> A second implementation reads the original CSVs using only Python’s standard library. Equal counts could hide a swap of two people, so we compare exact membership privately. Both engines agree. We also rebuilt the data with date shifting reversed. Every patient kept their place in the cohort.

### 1:45–2:25 · Three bad inputs and a refusal

**Action** In Defense Lab scroll to the final rows for unknown patient, impossible date and unsupported unit. Return to Studio, select At any time and execute.

> These are results from our last isolated demonstration. We introduced an event for an unknown patient, an impossible February date and an unsupported HbA1c unit. All three were rejected. Now I’ll change only the timing rule. Comparing two nearby answers could expose a small group. ClinVault withholds this variant, with no hidden count or receipt. A shared ledger checks both directions of the difference, including after a restart.

### 2:25–2:45 · Evidence

**Action** Reload the official question, execute, scroll to Research receipt and open Canonical query. Return to Defense Lab and show the concurrent and corruption checks.

> The released result has a query, dataset fingerprint and checksum. This detects edits, but anyone could recompute it. In the lab, only one conflicting concurrent request succeeded. A damaged ledger prevented release. All fifteen synthetic checks passed.

### 2:45–3:00 · Boundaries

**Action** Open Privacy Firewall and finish on Limits.

> The timing example shows why a minimum count alone is insufficient. Pairwise checks still leave inference risks from multiple answers or outside knowledge. This is a local research prototype for synthetic data. Thank you.
