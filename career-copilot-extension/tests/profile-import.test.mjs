import assert from "node:assert/strict";
import test from "node:test";
import { parseProfileYaml } from "../dist/shared/profile-import.js";

test("imports Python profile facts and exact saved answers without inventing personal data", () => {
  const profile = parseProfileYaml(`
facts:
  - id: proj.api.01
    type: project
    text: Built a documented API
    tags: [python, api]
    repo_url: https://example.test/api
    tools: [Python, FastAPI]
    outcome: 20 tests passed
  - id: edu.cs.01
    type: education
    text: Computer Science degree
    institution: Example University
    degree: BSc
    branch: Computer Science
    graduation_year: 2025
    graduation_month: 6
    cgpa: 3.8
    location: Example City
skills: [Python, FastAPI]
target_roles: [Backend Engineer]
target_locations: [Remote, Example City]
notice_period_days: 14
availability_date: "2025-07-01"
linkedin_url: https://linkedin.example.test/profile
canonical_answers:
  "Are you authorized to work here?": "Yes"
  "Are you willing to relocate?": "No"
`);

  assert.equal(profile.personal.fullName, "");
  assert.equal(profile.personal.email, "");
  assert.equal(profile.personal.location.willingToRelocate, false);
  assert.equal(profile.preferences.visaStatus, "");
  assert.equal(profile.projects[0].name, "Built a documented API");
  assert.deepEqual(profile.skills.technical, ["Python", "FastAPI"]);
  assert.deepEqual(profile.skills.tools, ["Python", "FastAPI"]);
  assert.equal(profile.education[0].endDate, "2025-06");
  assert.equal(profile.education[0].gpa, "3.8");
  assert.deepEqual(profile.targetRoles, ["Backend Engineer"]);
  assert.deepEqual(profile.targetLocations, ["Remote", "Example City"]);
  assert.equal(profile.preferences.noticePeriodDays, 14);
  assert.equal(profile.personal.links.linkedin, "https://linkedin.example.test/profile");
  assert.deepEqual(profile.canonicalAnswers, {
    "Are you authorized to work here?": "Yes",
    "Are you willing to relocate?": "No",
  });

});

test("maps the Python profile's top-level eligibility fields when education facts are absent", () => {
  const profile = parseProfileYaml(`
  facts: []
  skills: [Python]
  target_roles: [Backend Engineer]
  target_locations: [Remote]
  graduation_year: 2027
  graduation_month: 8
  degree_branch: Computer Science
  cgpa: 8.6
  `);

  assert.deepEqual(profile.education.map((entry) => ({
    fieldOfStudy: entry.fieldOfStudy,
    endDate: entry.endDate,
    gpa: entry.gpa,
  })), [{
    fieldOfStudy: "Computer Science",
    endDate: "2027-08",
    gpa: "8.6",
  }]);
  assert.deepEqual(profile.targetLocations, ["Remote"]);
});

test("rejects malformed YAML with a safe error", () => {
  assert.throws(() => parseProfileYaml("facts: [unterminated"), /not valid YAML/);
  assert.throws(() => parseProfileYaml("unrelated: value"), /recognizable Career Copilot profile fields/);
});
