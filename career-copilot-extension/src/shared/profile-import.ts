import { JSON_SCHEMA, load } from "../vendor/js-yaml.mjs";
import { DEFAULT_PROFILE, Profile } from "./profile.js";
import { normalizeProfile } from "./storage.js";

type Data = Record<string, unknown>;

function object(value: unknown): Data {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Data
    : {};
}

function text(value: unknown): string {
  return typeof value === "string" || typeof value === "number" ? String(value) : "";
}

function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function unique(values: string[]): string[] {
  return [...new Set(values.map((value) => value.trim()).filter(Boolean))];
}

function month(value: unknown): string {
  const date = text(value);
  if (/^\d{4}-\d{2}$/.test(date)) return date;
  if (/^\d{4}$/.test(date)) return `${date}-01`;
  return "";
}

function fullName(personal: Data): string {
  const supplied = text(personal.fullName || personal.full_name);
  if (supplied) return supplied;
  return [text(personal.firstName || personal.first_name), text(personal.lastName || personal.last_name)]
    .filter(Boolean)
    .join(" ");
}

export function parseProfileYaml(yamlText: string): Profile {
  let parsed: unknown;
  try {
    parsed = load(yamlText, { schema: JSON_SCHEMA });
  } catch {
    throw new Error("The selected file is not valid YAML.");
  }
  const root = object(parsed);
  if (!["facts", "skills", "target_roles", "targetRoles", "graduation_year", "degree_branch"]
    .some((key) => key in root)) {
    throw new Error("The selected YAML does not contain recognizable Career Copilot profile fields.");
  }
  const rawPersonal = object(root.personal);
  const rawLinks = object(rawPersonal.links || root.links);
  const facts = list(root.facts).map(object);
  const projects = facts.filter((fact) => fact.type === "project").map((fact, index) => ({
    id: text(fact.id) || `imported-project-${index + 1}`,
    name: text(fact.name) || text(fact.title) || text(fact.text),
    description: text(fact.text),
    tags: list(fact.tags).map(text).filter(Boolean),
    repoUrl: text(fact.repo_url || fact.repoUrl),
    demoUrl: text(fact.demo_url || fact.demoUrl),
    outcome: text(fact.outcome),
    tools: list(fact.tools).map(text).filter(Boolean),
    yourRole: text(fact.your_role || fact.yourRole),
    teamSize: typeof fact.team_size === "number" ? fact.team_size : null,
  }));
  const experience = facts.filter((fact) => fact.type === "work").map((fact, index) => ({
    id: text(fact.id) || `imported-work-${index + 1}`,
    company: text(fact.company),
    title: text(fact.role) || text(fact.title),
    startDate: month(fact.start_date || fact.startDate),
    endDate: text(fact.end_date || fact.endDate) || "present",
    location: text(fact.location),
    description: text(fact.text) || text(fact.description),
    technologies: list(fact.tools).map(text).filter(Boolean),
    isCurrent: !fact.end_date && !fact.endDate,
  }));
  const educationFacts = facts.filter((fact) => fact.type === "education");
  const rootGraduation = root.graduation_year
    ? `${text(root.graduation_year)}-${String(root.graduation_month || "").padStart(2, "0")}`
    : "";
  const education = educationFacts.map((fact, index) => {
    const graduation = `${text(fact.graduation_year)}-${String(fact.graduation_month || "").padStart(2, "0")}`;
    return {
      id: text(fact.id) || `imported-education-${index + 1}`,
      institution: text(fact.institution),
      degree: text(fact.degree),
      fieldOfStudy: text(fact.branch) || text(fact.field_of_study) || text(root.degree_branch),
      startDate: "",
      endDate: month(graduation) || month(rootGraduation),
      gpa: text(fact.cgpa) || text(root.cgpa) || undefined,
      location: text(fact.location),
    };
  });
  if (education.length === 0 && (root.degree_branch || rootGraduation || root.cgpa)) {
    education.push({
      id: "imported-education-summary",
      institution: "",
      degree: "",
      fieldOfStudy: text(root.degree_branch),
      startDate: "",
      endDate: month(rootGraduation),
      gpa: text(root.cgpa) || undefined,
      location: "",
    });
  }
  const skills = list(root.skills).map(text).filter(Boolean);
  const tools = facts.flatMap((fact) => list(fact.tools).map(text).filter(Boolean));
  const answers = object(root.canonical_answers || root.canonicalAnswers);
  const location = object(rawPersonal.location);
  const links = {
    linkedin: text(rawLinks.linkedin || root.linkedin_url || root.linkedinUrl),
    github: text(rawLinks.github || root.github_url || root.githubUrl),
    portfolio: text(rawLinks.portfolio || root.portfolio_url || root.portfolioUrl),
    twitter: text(rawLinks.twitter),
  };
  const imported = {
    ...DEFAULT_PROFILE,
    personal: {
      ...DEFAULT_PROFILE.personal,
      fullName: fullName(rawPersonal),
      email: text(rawPersonal.email || root.email),
      phone: text(rawPersonal.phone || root.phone),
      location: {
        ...DEFAULT_PROFILE.personal.location,
        city: text(location.city),
        state: text(location.state),
        country: text(location.country),
        postalCode: text(location.postalCode || location.postal_code) || undefined,
      },
      links,
    },
    experience,
    education,
    projects,
    targetRoles: list(root.target_roles || root.targetRoles).map(text).filter(Boolean),
    targetLocations: list(root.target_locations || root.targetLocations).map(text).filter(Boolean),
    skills: {
      technical: unique(skills),
      tools: unique(tools),
      languages: list(root.languages).map(text).filter(Boolean),
    },
    preferences: {
      ...DEFAULT_PROFILE.preferences,
      noticePeriodDays: typeof (root.notice_period_days ?? root.noticePeriodDays) === "number"
        && Number.isFinite(root.notice_period_days ?? root.noticePeriodDays)
        && Number(root.notice_period_days ?? root.noticePeriodDays) >= 0
        ? Number(root.notice_period_days ?? root.noticePeriodDays)
        : undefined,
      availabilityDate: text(root.availability_date || root.availabilityDate) || undefined,
    },
    canonicalAnswers: Object.fromEntries(
      Object.entries(answers).filter((entry): entry is [string, string] => typeof entry[1] === "string"),
    ),
  };
  return normalizeProfile(imported);
}
