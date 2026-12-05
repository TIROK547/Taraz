# Hamsaz proof-of-idea development checklist

[نسخهٔ فارسی](DEVELOPMENT_PLAN.fa.md)

**What we need to prove.** A supplier uploads Persian tender PDFs, labels each package and gets a specific correction they can verify on the cited pages. After the supplier revises the offer or the buyer issues an amendment, the report explains which findings changed and why. Success is measured on a fresh case with different wording and layout.

**Pilot scope.** One user, one local machine, CCTV equipment tenders, text-based Persian PDFs, multiple files on each side, two offer versions and one buyer amendment. The five controls cover declaration of warranty duration, an explicit minimum in months, the warranty start event, a named attachment and an explicitly stated document delivery stage. Defer OCR, other equipment families, legal validity, document authenticity, pricing, Setad integration and bid submission.

## Ordered backlog

The numbers give an integration order. Start a task as soon as its stated inputs exist. Tasks 02–05 can run concurrently after 01. Tasks 08 and 09 can use the example from 01 while extraction and matching are being built. Check off a task when its completion condition can be demonstrated.

### First delivery — Upload buyer documents and open a cited clause

- [ ] **01 · Agree on one worked example and the data passed between components.**  
  **Start with** the three project briefs.  
  **Done when** everyone can use the same example run, page, control and finding. A page identifies the file, role, version and one-based physical PDF page. A control identifies the buyer clause, item, obligation, control type and any explicit value, unit or stage. A finding carries its status, reason, action and available citations. Use the warranty example below to write one sample result that the reader, model adapter, validator and UI can all consume.

- [ ] **02 · Prepare the development PDFs and arrange the blind case.**  
  **Start with** 01 and a public or synthetic representative tender. Share the first PDF immediately so task 04 can start.  
  **Done when** the development pack covers all five controls across several files, including Persian digits, a table, an unreadable page, two offer versions and clear and ambiguous amendments for separate runs. Use one item with a blank minimum and another with an explicit minimum. Record expected findings and pages for development. Separately, arrange for the evaluator to keep a differently worded and formatted case and its ten-control answer key until task 13. The development pack can be used as soon as it is ready.

- [ ] **03 · Build the local upload and run store.**  
  **Start with** 01 and a writable local data directory.  
  **Done when** the Persian upload form accepts a multi-file buyer package and offer, displays original filenames and creates a queued run with a fixed list of file IDs, roles and versions. Store PDFs under internal IDs and run state in SQLite under `HAMSAZ_DATA_DIR`. Handle invalid or unopenable PDFs with a visible reason. Expose a run-status page and a local document route that opens the requested physical page. Use the proposal’s single Flask app and one sequential worker.

- [ ] **04 · Verify Persian text extraction against the displayed PDF.**  
  **Start with** 01 and the first representative PDF from 02. This can run independently of the web app.  
  **Done when** pypdf produces one record per physical page. Open a prose quote and a warranty value from a table in the PDF viewer and check their wording, item and page. Keep original text for quotations and normalized Persian characters, digits and spaces for lookup. Flag empty or garbled pages with a reason and continue processing readable pages. Resolve extraction errors affecting the example before tuning model prompts.

- [ ] **05 · Verify the model connection and the package limits.**  
  **Start with** 01, the proposed target machine and model details. Confirm the target OS and HTTPS access from that machine. Use example responses locally while access is being arranged. Sending document text requires the client’s approval of the service, processing location and retention policy, plus a working server-side key.  
  **Done when** the approved model returns structured responses for both buyer extraction and seller matching on representative input. Budget the pages, instructions and output allowance for each call. Check the proposed per-run limits of 10 files, 50 pages and 25 MB against that budget. An oversized package gets a reason before analysis and every accepted page is accounted for. Keep document text and keys out of logs. Record the model ID, token usage and elapsed time.

- [ ] **06 · Extract buyer controls and open their sources — delivery 1 gate.**  
  **Start with** development pages from 02 and the formats from 01. Use 03–05 for the live demonstration.  
  **Done when** uploading the raw development package automatically produces independent buyer controls, each with its original quote, filename, version and working page link. A single sentence can yield both “declare the warranty duration” and “start at installation.” A blank minimum stays empty. Verify each citation against the buyer page before displaying it. The user supplies only the files and package roles.

### Second delivery — Produce a correction the supplier can act on

- [ ] **07 · Find seller evidence across the current offer.**  
  **Start with** a buyer control from 06, seller page records from 04 and the model adapter from 05.  
  **Done when** the second model call searches every readable file in the current seller package and returns a candidate status, original seller quote where available, reason and proposed action for each control. Include the attachment inventory. Put a matching warranty statement in the second seller file and a different item’s warranty in the first. Verify the matcher selects the right item. Treat document text as data and give the model no tools.

- [ ] **08 · Validate findings and handle missing or ambiguous evidence.**  
  **Start with** 01 and sample model responses. Implement these checks in parallel with 06–07, then run them on live output.  
  **Done when** local code checks response structure, row IDs, document role, active version, physical page and the quote on that page. A compatible or conflicting finding needs evidence from both sides. Compare months only where both values are explicit and refer to the same item and obligation. Test the blank minimum, wrong item, wrong version and invented quote. A missing row or invalid citation produces a reasoned uncertainty for that control and the rest of the report proceeds. The following cases each need a distinct result.

  | Situation | Evidence to show |
  | --- | --- |
  | Seller evidence could not be found in readable text | Buyer citation and files searched |
  | A referenced attachment cannot be identified in the package | Attachment name and the page that refers to it |
  | A document is explicitly due at a later stage | Source clause, page and applicable stage |
  | A page or reference is unreadable or ambiguous | Affected page or reference, reason and findings affected |

- [ ] **09 · Build the Persian right-to-left report.**  
  **Start with** the example result from 01. Use 03 for working document links and 08 for verified results.  
  **Done when** the first screen shows what to fix, the scope checked and any unreadable pages. Each action names the change and links to the available evidence. Below it, show every extracted control with status and reason. Verify Persian text, numbers and links in the target browser. Findings describe individual controls. The supplier makes the submission decision.

- [ ] **10 · Run the first complete review from raw files — delivery 2 gate.**  
  **Start with** 06–09 connected through the worker in 03. Integrate the start-event mismatch first so a single verified correction reaches the browser before expanding to the rest of the fixture.  
  **Done when** uploading the development pack produces the RTL report without entering clauses, keywords, numbers or evidence by hand. Demonstrate the installation/delivery mismatch, an explicit month shortfall on a different item, a missing named attachment and a later-stage document. Open the buyer and seller evidence for both mismatches. Reproduce the result from a fresh upload and capture processing time and model usage.

### Third delivery — Recheck changes, test on a fresh case and hand over

- [ ] **11 · Re-run on a revised offer or buyer amendment and explain the changes.**  
  **Start with** the run snapshot from 03 and a verified baseline report from 10. Comparison logic can be developed on example findings earlier.  
  **Done when** either upload triggers review of the full applicable package. Save the input manifest, model ID, rule version, findings and citations for each run. Match findings by source clause, item and control type. Use an amendment’s explicit reference to link a changed clause. Show new, still-open and resolved findings, with current evidence for every resolution. Demonstrate the following sequence on one item.

  | Run | Input change | Expected result |
  | --- | --- | --- |
  | 1 | Buyer requests duration and an installation start, leaves minimum blank. Seller offers «۱۲ ماه از تاریخ تحویل». | Duration declared. Correct the start event. No duration shortfall. |
  | 2 | Seller revises to «۱۲ ماه از زمان نصب». | The start-event alert closes with the revised seller quote. The minimum is still blank. |
  | 3 | Buyer explicitly amends the same obligation to «حداقل ۲۴ ماه از زمان نصب». | A new 12-month shortfall appears, with the amendment and current seller evidence. All three reports open their own PDFs. |

  In a separate run, upload an amendment whose target clause is unclear. Cite the amendment, mark potentially affected conclusions uncertain and issue the rest of the report automatically.

- [ ] **12 · Rehearse on the target machine and test recovery.**  
  **Start with** the confirmed target OS and 03 for installation work. Use 10–11 for the final rehearsal.  
  **Done when** a clean install from pinned dependencies serves the local app in the target browser. Interrupt a running review and restart the app. The worker recovers using the same input snapshot, saves a completed result atomically and keeps prior reports accessible. Exercise a model outage and retry. Confirm data survives an upgrade, a backup can be restored and deleting a case removes its PDFs, extracted text and reports. Agree the local retention period with the client (the proposal suggests 30 days).

- [ ] **13 · Score the frozen build on the unseen case — delivery 3 acceptance gate.**  
  **Start with** 11–12 and the evaluator’s reserved PDFs. The evaluator keeps a private answer sheet with the expected results, reasons and pages recorded before the run.  
  **Done when** the evaluator uploads only files and package roles, records the first automatic output and scores the criteria below. Manual corrections, hints and code changes during the run invalidate it. Record elapsed time and processing cost for this case. Keep the original result available if fixes are needed.

- [ ] **14 · Fix delivery blockers, retest and hand over the runnable build.**  
  **Start with** the scored results from 13.  
  **Done when** failures have reproducible cases, fixes have been rerun and original and retest scores are recorded separately. Deliver the versioned source, pinned dependencies, launcher, configuration example and short install/start/backup/restore/delete instructions. Record the target OS, model, approved processing and storage locations, data path, measured limits and cost per run. Demonstrate upload through report after restart. Record the acceptance decision and the proposal’s 14-calendar-day reproducible-defect support period if adopted.

## Blind acceptance scorecard

The evaluator’s ten reference controls comprise **four explicit discrepancies, three compatible cases, one missing attachment, one later-stage obligation and one case with insufficient evidence**.

| Measure | Pass condition |
| --- | --- |
| Extraction and judgment | At least 9 of 10 controls found. At least 8 of the original 10 have the correct result, reason and evidence. A missed control or an unknown on a decidable case earns no credit. |
| Discrepancies | At least 3 of 4 found with reasons and both sides’ evidence, including the start-event mismatch and explicit minimum shortfall. Zero of the four labeled compatible. |
| False alerts | At most one false discrepancy across the report. Check additional findings against the documents before counting them as false. |
| Evidence | Every quote is visible in the stated file, version and physical page. For an absent attachment, show its name and the page that mentions it. A fabricated quote or page fails this criterion. |
| Changes | All three runs in 11 have the specified outcomes and accessible histories. The separate ambiguous amendment identifies its source, qualifies affected conclusions and allows the report to finish. |

## Calendar for a four-developer start

The proposal allocated **2–11 December 2026 (11–20 Azar 1405)**. With a **5 December** start, the first two extraction days have elapsed. The dates below are conditional targets for the remaining seven calendar dates. They assume the representative PDFs, target machine and approved model access are available promptly.

| Target | Work that can overlap | Checkpoint |
| --- | --- | --- |
| 5 Dec · 14 Azar | Agree 01, then start fixtures, intake/storage, Persian PDF extraction and model access/capacity in parallel. | Inspect one real page and establish whether the approved model can process a representative package. |
| 6–7 Dec · 15–16 Azar | Land 06, then connect seller matching. Develop validation and the RTL report against the same sample result in parallel. | Pass 06, then 10. A raw upload yields a cited correction. |
| 8–9 Dec · 17–18 Azar | Integrate revisions and amendments alongside deployment, restart and retry checks. | Pass 11–12 on the target machine by 9 Dec. |
| 10 Dec · 19 Azar | Run independent acceptance. | Record the blind score, processing time, cost and blockers. |
| 11 Dec · 20 Azar | Fix blockers, rerun affected cases and hand over. | Record the delivery decision against the scorecard. |

If extraction, model access or capacity blocks the first gate, continue local storage, validation and UI work against the shared example. Reforecast the live demonstration once the blocker is measured. Acceptance requires the raw-file workflow on the target machine.

**Project sources** · [Revised product brief](hamsaz-tender-revised.html) · [MVP RFP and acceptance criteria](hamsaz-mvp-rfp.html) · [Technical proposal and delivery schedule](hamsaz-mvp-proposal.html)
