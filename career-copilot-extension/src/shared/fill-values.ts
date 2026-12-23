import { Profile } from "./profile.js";
import { isConsentOrAttestation, exactScreeningAnswer } from "./screening-answers.js";

export interface FillField {
  id: string;
  kind: "text" | "select" | "radio" | "checkbox";
  label: string;
  question: string;
  options?: string[];
}

const PROFILE_FIELDS: Array<{ label: string; value: (profile: Profile) => string }> = [
  { label: "first name", value: (p) => p.personal.fullName.trim().split(/\s+/)[0] || "" },
  { label: "last name", value: (p) => p.personal.fullName.trim().split(/\s+/).slice(1).join(" ") },
  { label: "full name", value: (p) => p.personal.fullName },
  { label: "email", value: (p) => p.personal.email },
  { label: "phone", value: (p) => p.personal.phone },
  { label: "linkedin", value: (p) => p.personal.links.linkedin },
  { label: "github", value: (p) => p.personal.links.github },
  { label: "portfolio", value: (p) => p.personal.links.portfolio || "" },
  { label: "city", value: (p) => p.personal.location.city },
  { label: "state", value: (p) => p.personal.location.state },
  { label: "postal code", value: (p) => p.personal.location.postalCode || "" },
  { label: "zip code", value: (p) => p.personal.location.postalCode || "" },
  { label: "country", value: (p) => p.personal.location.country },
  { label: "institution", value: (p) => p.education[0]?.institution || "" },
  { label: "school", value: (p) => p.education[0]?.institution || "" },
  { label: "degree", value: (p) => p.education[0]?.degree || "" },
  { label: "field of study", value: (p) => p.education[0]?.fieldOfStudy || "" },
  { label: "major", value: (p) => p.education[0]?.fieldOfStudy || "" },
  { label: "graduation year", value: (p) => p.education[0]?.endDate?.slice(0, 4) || "" },
  { label: "graduation date", value: (p) => p.education[0]?.endDate || "" },
  { label: "gpa", value: (p) => p.education[0]?.gpa || "" },
  { label: "cgpa", value: (p) => p.education[0]?.gpa || "" },
  { label: "notice period", value: (p) => p.preferences.noticePeriodDays === undefined ? "" : String(p.preferences.noticePeriodDays) },
  { label: "availability date", value: (p) => p.preferences.availabilityDate || "" },
];

// Another person's details, or a name part the profile does not hold.
const NOT_OWN_DETAILS = /\b(?:emergency|referr(?:al|er|ed)|references?|referee|recruiter|manager|parent|guardian|middle name)\b/i;

function normalize(value: string): string {
  return value.trim().replace(/\s+/g, " ").toLowerCase();
}

function exactOption(value: string, options: string[] = []): string | undefined {
  return options.find((option) => normalize(option) === normalize(value));
}

export function resolveFillValues(profile: Profile, fields: FillField[]): Record<string, string> {
  const values: Record<string, string> = {};
  const usedProfileFields = new Set<string>();

  for (const field of fields) {
    if (isConsentOrAttestation(field.label) || isConsentOrAttestation(field.question)) continue;
    if (NOT_OWN_DETAILS.test(`${field.label} ${field.question}`)) continue;
    let value: string | undefined;
    if (field.kind === "checkbox") {
      const answer = exactScreeningAnswer(profile.canonicalAnswers || {}, field.question);
      if (answer && ["yes", "true", "checked"].includes(answer.trim().toLowerCase())) value = answer;
    } else if (field.kind === "radio") {
      const answer = exactScreeningAnswer(profile.canonicalAnswers || {}, field.question);
      value = answer && exactOption(answer, field.options);
    } else {
      const normalizedLabel = normalize(field.label);
      // A field labelled only "Name" asks for the full name.
      const nameOnly = normalize(field.question).replace(/[^a-z]/g, "") === "name";
      const profileField = PROFILE_FIELDS.find((candidate) =>
        !usedProfileFields.has(candidate.label) &&
        (nameOnly ? candidate.label === "full name" : normalizedLabel.includes(candidate.label))
      );
      if (profileField) {
        const profileValue = profileField.value(profile).trim();
        const option = field.kind === "select" ? exactOption(profileValue, field.options) : profileValue;
        if (option) {
          value = option;
          usedProfileFields.add(profileField.label);
        }
      }
      if (!value) {
        const answer = exactScreeningAnswer(profile.canonicalAnswers || {}, field.question);
        value = field.kind === "select" ? exactOption(answer || "", field.options) : answer;
      }
    }

    if (value) values[field.id] = value;
  }
  return values;
}
