# Submission notes

## Five-point summary

- An engineer can upload a six-column CSV or start with 360 synthetic records.
- A service timeline highlights error bursts in 15-minute windows.
- Local analysis found 10 payments errors in the flagged window.
- Report generation combines grouped, sanitized evidence with a Groq hypothesis and investigation step.
- Thirteen automated checks passed. Live model and deployment verification remain pending.

## Draft email

Subject: AI-35 Server Log Incident Summarizer

Hello,

Please find my AI-35 Server Log Incident Summarizer project attached. It includes the Streamlit source, synthetic dataset, prompts and results from 13 passing automated checks. The sample demonstrates a payments spike with 10 errors in one 15-minute window. The README covers setup and the remaining live deployment check.

Regards,  
Akhilesh Jayapriyan YC

## Six-slide outline

1. On-call problem — turn repetitive application errors into an actionable incident report.
2. Dataset — describe the six fields and show the included synthetic sample.
3. Architecture — trace upload, validation, masking, grouping and the Groq boundary.
4. Detection — show the payments spike and explain the previous-window rule.
5. Reporting — walk through the report sections, hypotheses and measured evidence.
6. Verification — show test results, prompt revision and pending live validation.
