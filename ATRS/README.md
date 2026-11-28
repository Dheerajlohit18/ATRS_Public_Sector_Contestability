# Team Avengers ATRS revision 0.2.2

This revision addresses the shared conversation review dated 26 November 2026. Read ATRS_Revised_Research_Proposal.docx and validation/CODEBOOK.md first.

The corrected lexical notebook has executed locally. The seven main counts remain 16, 4, 20, 23, 3, 6 and 11 out of 153. The affected-person review cue falls from 37 to 36 after excluding the affordability homonym and the template prompt. Changes_from_0.2.1.csv identifies the affected record. The adjacent-sentence scope diagnostic falls from 26 to 25. Rule definitions and all source-linked evidence are in atrs_results_ai_assisted_lexical_census_20261127T100457021747Z/audit.

## Reproduce the wording census

Install requirements.txt using Python 3.12. Extract ATRS_Kaggle_Input.zip into input_data beneath this project. Run python run_lexical.py, or execute ATRS_0.2.2_Source.ipynb in Jupyter. ATRS_DATA_FILE may specify the path to the frozen atrs_records.json explicitly. On Kaggle attach the unzipped frozen dataset and execute the source notebook. The bundled guidance archive is already embedded in the notebook. A new execution writes a dated result directory, a result ZIP and ATRS_0.2.2_Local_Executed.ipynb.

The package includes the local execution and ATRS_0.2.2_Kaggle_Executed.ipynb. The Kaggle export records a successful run on 27 November 2026. All 26 cells match the 0.2.2 source and all 16 displayed tables match the local run. The notebook reports a generated results ZIP. The separate Kaggle results ZIP was not part of the supplied files. Earlier Kaggle evidence and the prior proposal remain under history.

## Complete independent validation

The proposed extension uses two distinct reviewers across all 153 records, expanding the shared chat's sample recommendation. Each receives a blank form and source_context.csv with no machine predictions. Reviewers should work independently before seeing machine outputs or each other's codes. Read the codebook for the pilot, source evidence, coding categories and adjudication procedure.

The two CSV review forms each contain 2,448 variable rows and accompany the Excel workbooks. The project author confirmed completion on 27 November 2026. The validation script checks those inputs and reports code agreement and disagreements. See reviewer_forms/HOW_TO_COMPLETE.txt for the command used and the provenance of the submitted codes.

## Publication status

The target journal is Government Information Quarterly. See Target_Journal.txt. Publication readiness remains pending in publication_status.json.

Writing can begin with the frozen corpus, lexical methods and descriptive results. Submission still requires completed independent validation, an argued contribution beyond overlapping ATRS audits, a complete manuscript and author review. The proposed contribution concerns connected challenge procedures, nonapplicability reasoning and routine versus person-initiated review. The source literature and remaining full-text checks are described in the revised proposal. The current full journal author guide could not be retrieved, so detailed submission formatting requires confirmation.

The new rules address two demonstrated errors. Remaining semantics require independent assessment. The new human evidence cannot be supplied by another automatic pass. Current machine labels and their sum remain descriptive wording measures. Eligibility for substantive analysis, human agreement, semantic accuracy, actual appeal effectiveness and journal acceptance are unestablished.

AI assistance was used in proposal revision, source discovery, code modification and technical checks. Both authors must review and take responsibility for any submitted work and complete the publisher disclosure as appropriate.

## Integrity and verification

Run python verify_release.py before reproduction to check the supplied package. It checks the complete recursive inventory and every file hash, including nested ZIP integrity. Rerunning analysis changes generated files, so verification should be performed on the pristine extracted release. The numerical and source checks inside the notebook also run during reproduction. Technical_Review.md records verification scope and outstanding work.

## Corrected review script and forms, 27 November 2026

Use reviewer_forms/dheeraj_review.csv and reviewer_forms/faith_review.csv to run validation. The accompanying Excel forms cover all 153 records across 16 variables. Both reviewers have 2,448 rows marked completed with the author-confirmed date of 27 November 2026. The original blank forms remain in validation.

The script rejects blank/invalid dates, invalid machine labels, pending/draft inputs, equivalent reviewer identities and malformed source context. It checks adjudication before writing and publishes outputs only after every output file has been successfully staged. The supplied CSVs pass these technical checks. Both forms began with the same suggested codes, and all submitted codes matched. The observed agreement describes the submitted forms.

The analysis uses --attest-independent-human-reviews to record the project author’s declaration. The software verifies the input data and computes agreement. Follow validation/CODEBOOK.md for the review protocol and the script’s --help output for the command options.

To generate fresh forms in a new directory:

```bash
python validation_review.py --prepare-review-forms --output reviewer_forms_new
```

To display the supplied DVLA rows:

```bash
python validation_review.py --show-review-examples
```

Run the regression checks with `PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v`.
