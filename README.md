# Career Copilot

A local, single-user job-application toolkit. It includes a Python CLI for profile-grounded job
analysis and a Chrome extension for visible form filling on supported applicant-tracking sites.
It never submits an application or bypasses a CAPTCHA.

## Components

- [`career-copilot`](career-copilot/README.md): profile validation, job parsing, eligibility and
  evidence-based matching, résumé tailoring with Truth Guard, application tracking, feed-based
  discovery, interview preparation, outcome analytics, and browser autofill adapters.
- [`career-copilot-extension`](career-copilot-extension/): encrypted local profile/resume storage
  and visible-field autofill for Greenhouse, Lever, and Ashby.

## Quick start

1. Follow the Python setup in [`career-copilot/README.md`](career-copilot/README.md).
2. Provide your own verified `profile.yaml` and local API configuration. Personal profile data,
   tokens, database files, screenshots, application logs, resumes, job labels, and job postings are
   intentionally excluded from version control.
3. For the extension, run `npm ci` and `npm test` from `career-copilot-extension`, then load its
   generated `dist` folder as an unpacked Chrome extension.
4. Review all generated material and manually complete consent, attestation, sensitive questions,
   CAPTCHA/login challenges, and final submission.

The Workday Python adapter is best-effort and handles only the currently visible step; the
extension does not support Workday. On 2026-12-23 the extension filled one live application form
each on Greenhouse, Lever, and Ashby, with nothing submitted. This is a smoke test, not a measure of
field coverage or accuracy; the Python adapters have not been live-tested, and no personalized
quality metric is claimed. Check each portal's current terms and verify field accuracy yourself before real use.
