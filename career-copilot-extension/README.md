# Career Copilot browser extension

Manifest V3 extension source for Chrome and Microsoft Edge. It provides user-initiated autofill for visible application fields on **Greenhouse, Lever, and Ashby** only. Workday is a later target; LinkedIn, Naukri, and Internshala remain explicitly unsupported. It is not universal ATS support.

## Build and install locally

Run these commands from this directory:

```bash
npm ci
npm test
npm run package
```

For Chrome, open `chrome://extensions/`; for Edge, open `edge://extensions/`. Enable Developer mode, choose **Load unpacked**, and select this extension's `dist` folder. `npm run package` creates `career-copilot-extension.zip` from the built `dist` files for store submission. For a release, review the manual checklist below in both browsers before uploading the package.

## First use and privacy

1. Open Settings from the extension popup.
2. Select your existing Python `profile.yaml` locally, then create and confirm a passphrase of at least 12 characters. Import runs in the extension page; the profile file is not sent to a server.
3. After the import, the profile is encrypted with PBKDF2-SHA-256 (600,000 iterations) and AES-GCM-256. Only the version, random salt, IV, and ciphertext are persisted in `chrome.storage.local`. The passphrase and derived key are not stored.
4. The profile stays unlocked for the current browser session. Its decrypted profile is cached in `chrome.storage.session`, accessible only to trusted extension contexts (not content scripts), so it remains available across applications and service-worker restarts. Browser restart or extension reload clears this session cache; unlock again to restore it. The passphrase and derived key are never persisted. The full profile is never sent to a page content script. After you explicitly choose to fill, only values matching currently visible eligible fields are returned to the isolated content script and placed into those form controls.
5. On a supported application page, choose **Fill visible step**. Review every field; the extension does not determine eligibility, press Next, or submit the application.
6. In Settings, choose a PDF, DOC, or DOCX resume up to 4 MiB (the browser's remaining extension-storage quota may impose a lower limit). It is encrypted on-device with the profile passphrase. Replace it by selecting another file, or remove it in Settings. The saved resume is unlocked only for the current browser session, like the profile.

The importer maps the Python profile's project, work, education, skills, target roles and locations, top-level graduation/degree/CGPA data, notice period, availability date, and profile links. It does not invent contact data absent from that file. Exact screening answers may be added in Settings as a JSON object whose keys are the complete question text and whose values are the saved answer. Only an exact question match is considered; unknown questions, sensitive disclosures, consent, attestations, and signature fields are left for the user.

For each application, choose **Attach saved resume** in the Career Copilot banner. This explicit action places the saved file in a uniquely identified resume field on supported Greenhouse, Lever, or Ashby forms; the extension does not submit. If the file field is ambiguous, rejects the file type, or the browser/site does not accept the attachment, choose **Choose resume** or use the site's own upload control and native picker. The extension never chooses or submits a file automatically.

No profile or resume contents are sent to cloud sync, an API, an AI/model service, or an analytics service. The encrypted profile and resume contents are stored locally; resume filename, type, and size are local metadata stored in clear text. Decrypted session data lives in `chrome.storage.session` with `TRUSTED_CONTEXTS` access and is cleared by browser restart or extension reload. The service worker resolves only values for supported visible fields and sends those values to its isolated content script, not the full profile or passphrase. Resume bytes are sent to the isolated content script only after **Attach saved resume** is clicked and are placed only in the selected ATS file input; the ATS page's own scripts can then access that field, as they can after manual file selection. Local encryption protects persistent data at rest; it does not protect an already-unlocked browser session or defend against malware or other extensions running in the browser.

Profiles saved by the earlier extension build with a co-located local encryption key are re-encrypted with the entered 12-character-minimum passphrase the first time they are unlocked after upgrading.

## Supported host coverage

| ATS | Injected application hosts | Status |
|---|---|---|
| Greenhouse | `boards.greenhouse.io`, `job-boards.greenhouse.io` | Initial support; visible-field matching |
| Lever | `jobs.lever.co` | Initial support; visible-field matching |
| Ashby | `jobs.ashbyhq.com` | Initial support; visible-field matching |
| Workday | None | Later target; not currently supported |
| LinkedIn, Naukri, Internshala | None | Explicitly out of scope |

ATS page layouts change; the host list is not a guarantee that every employer form or workflow is supported. Only the currently visible step is considered. The user advances multi-step flows manually.

## Safety behavior and limitations

- Autofill is always user-initiated and only fills empty, visible, supported controls. Existing values are preserved. During an explicit fill, only matched values needed for those visible controls are sent to the isolated content script; the full profile and passphrase are not sent to the page or its scripts.
- The extension never clicks a submit button, advances steps, chooses unknown answers, or fills consent/attestation fields.
- A CAPTCHA widget does not block ordinary field filling: Career Copilot fills supported visible non-CAPTCHA fields and clearly warns the user to complete the CAPTCHA themselves, then review and submit manually. An actual site-level bot block/interstitial that prevents normal form use stops filling. CAPTCHA controls are excluded; the extension never clicks challenge controls, reads or writes challenge tokens, solves/bypasses or hides challenges, or submits.
- Screening answers are used only when their complete question text matches a saved key. Unknown, consent, attestation, and sensitive questions (including work authorization, immigration, demographic, health, and criminal-history questions) remain untouched.
- Resume attachment requires a separate explicit click for each application. If a form cannot be identified safely or the browser/site rejects script-assisted file assignment, use the native upload control.
- The Python profile schema has no canonical screening-answer field; optional `canonical_answers`/`canonicalAnswers` data is imported if present, or answers can be entered in Settings.

## Manual test and release checklist

- [ ] Run `npm ci`, `npm test`, and `npm run package`; inspect the generated manifest and archive.
- [ ] Load the unpacked `dist` extension in current Chrome and Edge versions.
- [ ] Import a synthetic or authorized local profile; confirm the profile and resume contents in `chrome.storage.local` are encrypted, while unlocked data is limited to `chrome.storage.session` with trusted-context access and no passphrase or derived key.
- [ ] Restart the browser and verify the profile is locked; verify an incorrect passphrase does not unlock it and the correct passphrase does.
- [ ] Save a synthetic PDF, DOC, or DOCX resume up to 4 MiB; verify replacement and removal work, and larger/unsupported files are rejected.
- [ ] Apply to multiple test forms in one browser session and confirm no passphrase prompt is needed between applications; after browser restart or extension reload, verify the resume remains encrypted and can be restored by unlocking the profile.
- [ ] On each supported ATS host, test empty fields, preservation of existing values, exact saved answers, and unknown screening questions.
- [ ] Click **Attach saved resume** and confirm only the uniquely identified resume file input receives it. Test ambiguous/missing fields, incompatible `accept` types, and browser/site rejection; use **Choose resume** or the site's native file picker for fallback. Confirm no submit/next action occurs.
- [ ] Verify consent/attestation fields and hidden or later-step controls remain untouched; advance steps manually.
- [ ] Verify an interactive CAPTCHA and ordinary application fields on the same page allow only ordinary visible-field filling with a warning; complete CAPTCHA manually and review/submit yourself. Verify a site-level bot block/interstitial stops filling. Confirm no challenge control/frame/token or submit action is touched.
- [ ] Confirm the extension does not run on Workday, LinkedIn, Naukri, Internshala, or unrelated sites.

Automated tests use synthetic data only. Browser/portal tests must be completed manually before release.
