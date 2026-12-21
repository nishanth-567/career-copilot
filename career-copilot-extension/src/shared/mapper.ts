// Field mapping utilities - maps profile data to form fields
import { Profile } from "./profile.js";
import { PlatformConfig } from "./platform.js";

export interface FieldMapping {
  field: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
  value: string | File;
  confidence: number;
  label: string;
  type: "text" | "email" | "tel" | "url" | "select" | "textarea" | "file" | "radio" | "checkbox";
  required: boolean;
}

export interface FillResult {
  filled: FieldMapping[];
  skipped: { label: string; reason: string }[];
  confidence: number;
}

function findElement(selectors: string[]): HTMLElement | null {
  for (const selector of selectors) {
    try {
      const elements = document.querySelectorAll(selector);
      for (const el of elements) {
        if (isVisible(el as HTMLElement)) {
          return el as HTMLElement;
        }
      }
    } catch {
      continue;
    }
  }
  return null;
}

function isVisible(el: HTMLElement): boolean {
  const style = window.getComputedStyle(el);
  return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0" && el.offsetWidth > 0 && el.offsetHeight > 0;
}

function getFieldLabel(element: HTMLElement): string {
  // Try label element
  if (element.id) {
    const label = document.querySelector(`label[for="${element.id}"]`);
    if (label) return label.textContent?.trim() || "";
  }
  
  // Try parent label
  const parentLabel = element.closest("label");
  if (parentLabel) return parentLabel.textContent?.trim() || "";
  
  // Try aria-label
  if (element.getAttribute("aria-label")) return element.getAttribute("aria-label") || "";
  
  // Try placeholder
  if (element.getAttribute("placeholder")) return element.getAttribute("placeholder") || "";
  
  // Try name
  if (element.getAttribute("name")) return element.getAttribute("name") || "";
  
  // Try nearby text
  const prev = element.previousElementSibling;
  if (prev && (prev.tagName === "LABEL" || prev.tagName === "SPAN" || prev.tagName === "DIV")) {
    return prev.textContent?.trim() || "";
  }
  
  return "";
}

function calculateConfidence(label: string, fieldName: string, knownLabels: Set<string>): number {
  const normalized = label.toLowerCase();
  const normalizedName = fieldName.toLowerCase();
  
  let score = 0.3; // Base
  
  if (knownLabels.has(normalized)) score += 0.4;
  if (knownLabels.has(normalizedName)) score += 0.3;
  if (normalized.includes(fieldName.toLowerCase())) score += 0.2;
  if (fieldName.includes(normalized)) score += 0.1;
  
  return Math.min(1, score);
}

export async function mapFields(
  config: any,
  profile: any
): Promise<{ mappings: Map<string, FieldMapping>; skipped: { label: string; reason: string }[] }> {
  const mappings = new Map<string, FieldMapping>();
  const skipped: { label: string; reason: string }[] = [];
  
  // Known label mappings
  const fieldMappings = [
    { profileKey: "personal.fullName", split: true, selectors: ["firstName", "lastName"], knownLabels: new Set(["first name", "last name", "first", "last", "given name", "surname", "full name"]) },
    { profileKey: "personal.email", selectors: ["email"], knownLabels: new Set(["email", "email address", "e-mail"]) },
    { profileKey: "personal.phone", selectors: ["phone"], knownLabels: new Set(["phone", "phone number", "mobile", "telephone"]) },
    { profileKey: "personal.links.linkedin", selectors: ["linkedin"], knownLabels: new Set(["linkedin", "linkedin profile", "linkedin url"]) },
    { profileKey: "personal.links.github", selectors: ["github"], knownLabels: new Set(["github", "github profile", "github url"]) },
    { profileKey: "personal.links.portfolio", selectors: ["portfolio"], knownLabels: new Set(["portfolio", "portfolio url", "website", "personal website"]) },
    { profileKey: "personal.location.city", selectors: ["city"], knownLabels: new Set(["city", "town"]) },
    { profileKey: "personal.location.state", selectors: ["state"], knownLabels: new Set(["state", "province", "region"]) },
    { profileKey: "personal.location.zip", selectors: ["zip"], knownLabels: new Set(["zip", "zip code", "postal code", "postal"]) },
    { profileKey: "personal.location.country", selectors: ["country"], knownLabels: new Set(["country", "nationality"]) },
    { profileKey: "preferences.visaStatus", selectors: ["visaStatus", "workAuth"], knownLabels: new Set(["visa", "visa status", "work authorization", "work auth", "immigration status"]) },
    { profileKey: "preferences.salaryExpectation", selectors: ["salary"], knownLabels: new Set(["salary", "salary expectation", "compensation", "desired salary", "expected salary"]) },
    { profileKey: "preferences.noticePeriodDays", selectors: ["noticePeriod"], knownLabels: new Set(["notice period", "notice period (days)", "notice period (weeks)"]) },
    { profileKey: "preferences.gender", selectors: ["gender"], knownLabels: new Set(["gender", "sex"]) },
    { profileKey: "preferences.ethnicity", selectors: ["ethnicity"], knownLabels: new Set(["ethnicity", "race", "ethnic origin"]) },
    { profileKey: "preferences.veteranStatus", selectors: ["veteran"], knownLabels: new Set(["veteran", "veteran status", "military"]) },
    { profileKey: "preferences.disabilityStatus", selectors: ["disability"], knownLabels: new Set(["disability", "disability status"]) },
    { profileKey: "preferences.pronouns", selectors: ["pronouns"], knownLabels: new Set(["pronouns", "pronoun"]) },
    { profileKey: "preferences.salaryExpectation", selectors: ["salary"], knownLabels: new Set(["salary", "salary expectation", "compensation"]) },
  ];

  for (const mapping of fieldMappings) {
    const value = getNestedValue(profile, mapping.profileKey);
    if (!value) {
      skipped.push({ label: mapping.profileKey, reason: "No value in profile" });
      continue;
    }

    let element: HTMLElement | null = null;
    let matchedSelector = "";
    
    for (const selectorKey of mapping.selectors) {
      const selectors = config.selectors[selectorKey as keyof typeof config.selectors];
      if (selectors && Array.isArray(selectors)) {
        const el = findElement(selectors);
        if (el) {
          element = el;
          matchedSelector = selectorKey;
          break;
        }
      }
    }

    if (!element) {
      skipped.push({ label: mapping.profileKey, reason: "No matching field found on page" });
      continue;
    }

    const label = getFieldLabel(element);
    const confidence = calculateConfidence(label, mapping.profileKey, new Set(["email", "phone", "linkedin", "github"]));

    if (confidence < 0.5) {
      skipped.push({ label: mapping.profileKey, reason: `Low confidence (${(confidence * 100).toFixed(0)}%)` });
      continue;
    }

    const type = getFieldType(element);
    const valueStr = Array.isArray(value) ? value.join(", ") : String(value);
    const resumeFile = type === "file" ? await getResumeFile() : null;
    if (type === "file" && !resumeFile) {
      skipped.push({ label: mapping.profileKey, reason: "Resume file is not available to the extension" });
      continue;
    }

    mappings.set(mapping.profileKey, {
      field: element as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement,
      value: resumeFile || valueStr,
      confidence,
      label: label || mapping.profileKey,
      type,
      required: element.hasAttribute("required") || element.getAttribute("aria-required") === "true"
    });
  }

  // Handle resume upload
  const resumeInput = findElement(config.selectors.resume);
  if (resumeInput) {
    const file = await getResumeFile();
    if (file) {
      mappings.set("resume", {
        field: resumeInput as HTMLInputElement,
        value: file,
        confidence: 0.9,
        label: "Resume/CV",
        type: "file",
        required: true
      });
    }
  }

  return { mappings: new Map(Array.from(mappings.entries())), skipped };
}

function getNestedValue(obj: any, path: string): any {
  return path.split(".").reduce((o, k) => o?.[k], obj);
}

function getFieldType(element: HTMLElement): "text" | "email" | "tel" | "url" | "select" | "textarea" | "file" | "radio" | "checkbox" {
  const tag = element.tagName.toLowerCase();
  const type = element.getAttribute("type")?.toLowerCase();
  
  if (tag === "select") return "select";
  if (tag === "textarea") return "textarea";
  if (type === "file") return "file";
  if (type === "radio") return "radio";
  if (type === "checkbox") return "checkbox";
  if (type === "email") return "email";
  if (type === "tel") return "tel";
  if (type === "url") return "url";
  return "text";
}

async function getResumeFile(): Promise<File | null> {
  // This would need to be implemented with File System Access API
  // For now, return null - user will need to select manually
  return null;
}