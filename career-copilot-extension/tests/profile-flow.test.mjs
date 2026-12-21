import assert from "node:assert/strict";
import test from "node:test";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import { webcrypto } from "node:crypto";
import { resolveFillValues } from "../dist/shared/fill-values.js";
import { parseProfileYaml } from "../dist/shared/profile-import.js";
import { loadProfile, saveProfile } from "../dist/shared/storage.js";

if (!globalThis.crypto) globalThis.crypto = webcrypto;

test("imports, encrypts, unlocks, then resolves only safe values for visible fields", async () => {
  const items = new Map();
  globalThis.chrome = {
    storage: {
      local: {
        async get(keys) {
          const result = {};
          for (const key of Array.isArray(keys) ? keys : [keys]) {
            if (items.has(key)) result[key] = items.get(key);
          }
          return result;
        },
        async set(values) {
          for (const [key, value] of Object.entries(values)) items.set(key, value);
        },
        async remove(keys) {
          for (const key of Array.isArray(keys) ? keys : [keys]) items.delete(key);
        },
      },
    },
  };

  const passphrase = "synthetic-profile-passphrase";
  const plaintextMarker = "synthetic-private-profile-marker";
  const profile = parseProfileYaml(`
facts:
  - id: edu.cs.01
    type: education
    text: Synthetic degree
    institution: Synthetic University
    degree: BSc
    branch: Computer Science
    graduation_year: 2026
    graduation_month: 5
    cgpa: 8.5
    location: Test City
skills: [Python]
target_roles: [Engineer]
target_locations: [Remote]
graduation_year: 2026
graduation_month: 5
degree_branch: Computer Science
cgpa: 8.5
notice_period_days: 0
availability_date: "2026-06-01"
linkedin_url: https://example.test/profile
personal:
  full_name: ${plaintextMarker}
  email: synthetic@example.test
canonical_answers:
  "What is your preferred schedule?": "Full-time"
  "I agree to the terms": "Yes"
`);

  await saveProfile(profile, passphrase);
  const serializedStorage = JSON.stringify([...items.entries()]);
  assert.equal(serializedStorage.includes(plaintextMarker), false);
  assert.equal(serializedStorage.includes(passphrase), false);
  assert.deepEqual(Object.keys(items.get("career_copilot_profile")).sort(), [
    "ciphertext", "iv", "salt", "version",
  ]);

  const unlocked = await loadProfile(passphrase);
  assert.equal(unlocked.personal.fullName, plaintextMarker);
  assert.equal(unlocked.preferences.availabilityDate, "2026-06-01");
  assert.deepEqual(unlocked.targetLocations, ["Remote"]);
  const values = resolveFillValues(unlocked, [
    { id: "email", kind: "text", label: "email address", question: "Email address" },
    { id: "school", kind: "text", label: "school name", question: "School name" },
    { id: "major", kind: "text", label: "field of study", question: "Field of study" },
    { id: "grad-year", kind: "text", label: "graduation year", question: "Graduation year" },
    { id: "gpa", kind: "text", label: "GPA", question: "GPA" },
    { id: "notice", kind: "text", label: "Notice period", question: "Notice period" },
    { id: "availability", kind: "text", label: "Availability date", question: "Availability date" },
    { id: "schedule", kind: "radio", label: "", question: "What is your preferred schedule?", options: ["Full-time", "Part-time"] },
    { id: "consent", kind: "checkbox", label: "", question: "I agree to the terms" },
    { id: "unknown", kind: "text", label: "", question: "Unknown question" },
  ]);
  assert.deepEqual(values, {
    email: "synthetic@example.test",
    school: "Synthetic University",
    major: "Computer Science",
    "grad-year": "2026",
    gpa: "8.5",
    notice: "0",
    availability: "2026-06-01",
    schedule: "Full-time",
  });
});

test("content script requests only resolved values, never the unlocked profile or passphrase", async () => {
  const content = await readFile(new URL("../dist/content/entry.js", import.meta.url), "utf8");
  const worker = await readFile(new URL("../dist/background/service-worker.js", import.meta.url), "utf8");

  assert.match(content, /GET_FILL_VALUES/);
  assert.doesNotMatch(content, /GET_PROFILE|CACHE_PROFILE|passphrase|window\.postMessage/);
  assert.match(worker, /case "GET_FILL_VALUES":[\s\S]*?values: resolveFillValues/);
  assert.match(worker, /case "GET_PROFILE":[\s\S]*?isExtensionPage\(sender\)/);
});

test("saved resume attachment is explicit, targets the ATS file input, and never submits", async () => {
  const content = await readFile(new URL("../dist/content/entry.js", import.meta.url), "utf8");
  const worker = await readFile(new URL("../dist/background/service-worker.js", import.meta.url), "utf8");

  assert.match(content, /Attach saved resume/);
  assert.match(content, /savedResumeButton\.addEventListener\("click"/);
  assert.match(content, /GET_RESUME_FOR_ATTACH/);
  assert.match(content, /input\.files = transfer\.files/);
  assert.match(content, /Use the site's upload control/);
  assert.doesNotMatch(content, /requestSubmit\(|\.submit\(/);
  assert.doesNotMatch(content, /window\.postMessage/);
  assert.match(worker, /case "GET_RESUME_FOR_ATTACH":[\s\S]*?isSupportedContentPage\(sender\)/);
});

test("injected banner controls have contrasting button colors and visible keyboard focus", async () => {
  const content = await readFile(new URL("../dist/content/entry.js", import.meta.url), "utf8");

  assert.match(content, /background: primary \? "#00d9a5" : "#2563eb"/);
  assert.match(content, /color: primary \? "#0f172a" : "#ffffff"/);
  assert.match(content, /button\.style\.outlineColor = "#ffffff"/);
  assert.match(content, /button\.style\.boxShadow = "0 0 0 5px #1a1a2e"/);
  assert.match(content, /minHeight: "38px"/);
});

test("interactive CAPTCHA allows ordinary fields while site-level bot blocks stop", async () => {
  const helperSource = await readFile(
    new URL("../dist/shared/challenge-detection.js", import.meta.url),
    "utf8",
  );
  const helper = vm.runInNewContext(`${helperSource}\nCareerCopilotChallenge`);

  assert.equal(helper.classify({ captchaPresent: true, siteBlock: false }), "captcha");
  assert.equal(helper.shouldStopFill("captcha"), false);
  assert.equal(helper.isSiteBlockText("Complete the CAPTCHA to continue"), false);
  assert.equal(helper.isSiteBlockText("Access denied: unusual traffic detected"), true);
  assert.equal(helper.isChallengeField({
    identifyingText: "email address",
    insideCaptchaRegion: false,
  }), false);
  assert.equal(helper.isChallengeField({
    identifyingText: "captcha response",
    insideCaptchaRegion: false,
  }), true);
  assert.equal(helper.isChallengeField({
    identifyingText: "site verify",
    insideCaptchaRegion: true,
  }), true);
  assert.equal(helper.classify({ captchaPresent: true, siteBlock: true }), "blocked");
  assert.equal(helper.shouldStopFill("blocked"), true);
  assert.equal(helper.classify({ captchaPresent: false, siteBlock: true }), "blocked");

  const content = await readFile(new URL("../dist/content/entry.js", import.meta.url), "utf8");
  assert.match(content, /CareerCopilotChallenge\.shouldStopFill\(challenge\.state\)/);
  assert.match(content, /CareerCopilotChallenge\.shouldStopFill\(updatedChallenge\.state\)/);
  assert.match(content, /CareerCopilotChallenge\.isChallengeField/);
  assert.match(content, /Complete the CAPTCHA yourself, then review and submit manually/);
  assert.doesNotMatch(content, /contentWindow|contentDocument/);
});
