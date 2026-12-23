import assert from "node:assert/strict";
import test from "node:test";
import { DEFAULT_PROFILE } from "../dist/shared/profile.js";
import { resolveFillValues } from "../dist/shared/fill-values.js";

test("resolves only matching visible profile fields and exact safe answers", () => {
  const profile = structuredClone(DEFAULT_PROFILE);
  profile.personal.fullName = "Synthetic User";
  profile.personal.email = "synthetic@example.test";
  profile.canonicalAnswers = {
    "What is your preferred work arrangement?": "Remote",
    "I agree to the privacy policy": "Yes",
    "Unknown question?": "A private answer",
  };
  const fields = [
    { id: "email", kind: "text", label: "email address", question: "Email address" },
    { id: "work-arrangement", kind: "select", label: "", question: "What is your preferred work arrangement?", options: ["Remote", "On-site"] },
    { id: "work-auth", kind: "select", label: "authorized to work", question: "Are you authorized to work here?", options: ["No", "Yes"] },
    { id: "unknown", kind: "text", label: "", question: "Different question?" },
    { id: "consent", kind: "checkbox", label: "privacy policy", question: "I agree to the privacy policy" },
    { id: "signature", kind: "text", label: "Full name signature", question: "" },
  ];

  assert.deepEqual(resolveFillValues(profile, fields), {
    email: "synthetic@example.test",
    "work-arrangement": "Remote",
  });
});

test("requires exact available options for selects and radio answers", () => {
  const profile = structuredClone(DEFAULT_PROFILE);
  profile.personal.location.country = "Canada";
  profile.canonicalAnswers = { "What is your preferred schedule?": "Flexible" };

  assert.deepEqual(resolveFillValues(profile, [
    { id: "country", kind: "select", label: "country", question: "Country", options: ["Canada", "United States"] },
    { id: "schedule", kind: "radio", label: "", question: "What is your preferred schedule?", options: ["Full-time", "Part-time"] },
  ]), { country: "Canada" });
});

test("fills a field labelled only Name and leaves other people's details blank", () => {
  const profile = structuredClone(DEFAULT_PROFILE);
  profile.personal.fullName = "Synthetic User";
  profile.personal.email = "synthetic@example.test";
  const fields = [
    { id: "ref", kind: "text", label: "referrer email", question: "Referrer email" },
    { id: "name", kind: "text", label: "name* type here... systemfield name", question: "Name*" },
    { id: "email", kind: "text", label: "email* systemfield email", question: "Email*" },
  ];

  assert.deepEqual(resolveFillValues(profile, fields), {
    name: "Synthetic User",
    email: "synthetic@example.test",
  });
});
