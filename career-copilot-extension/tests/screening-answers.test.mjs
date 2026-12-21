import assert from "node:assert/strict";
import test from "node:test";
import { exactScreeningAnswer } from "../dist/shared/screening-answers.js";

test("returns only an exactly matching saved question answer", () => {
  const answers = { "Are you willing to relocate?": "Yes" };
  assert.equal(exactScreeningAnswer(answers, "Are you willing to relocate?"), "Yes");
  assert.equal(exactScreeningAnswer(answers, "Are you willing to relocate"), undefined);
  assert.equal(exactScreeningAnswer(answers, "are you willing to relocate?"), undefined);
  assert.equal(exactScreeningAnswer(answers, "Unknown question?"), undefined);
});

test("never fills consent or attestation questions", () => {
  const answers = {
    "I agree to the terms": "Yes",
    "I authorize the background check": "Yes",
  };
  assert.equal(exactScreeningAnswer(answers, "I agree to the terms"), undefined);
  assert.equal(exactScreeningAnswer(answers, "I authorize the background check"), undefined);
});

test("never fills sensitive screening questions even when an answer is saved", () => {
  const answers = {
    "Are you authorized to work here?": "Yes",
    "What is your gender?": "Prefer not to say",
  };
  assert.equal(exactScreeningAnswer(answers, "Are you authorized to work here?"), undefined);
  assert.equal(exactScreeningAnswer(answers, "What is your gender?"), undefined);
});
