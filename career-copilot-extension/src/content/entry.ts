interface FillItem {
  label: string;
}

interface FillField {
  id: string;
  kind: "text" | "select" | "radio" | "checkbox";
  label: string;
  question: string;
  options?: string[];
}

function fieldLabel(element: HTMLElement): string {
  const id = element.id;
  const label = id ? document.querySelector<HTMLLabelElement>(`label[for="${CSS.escape(id)}"]`) : null;
  const parentLabel = element.closest("label");
  return [
    label?.innerText,
    parentLabel?.innerText,
    element.getAttribute("aria-label"),
    element.getAttribute("placeholder"),
    element.getAttribute("name"),
    element.id
  ].filter(Boolean).join(" ").toLowerCase().replace(/[_-]+/g, " ");
}

function normalizeQuestion(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

function questionLabel(element: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement): string {
  const associatedLabel = element.labels?.[0]?.innerText;
  const fieldsetLabel = element.closest("fieldset")?.querySelector("legend")?.innerText;
  const labelledBy = element.getAttribute("aria-labelledby")
    ?.split(/\s+/)
    .map((id) => document.getElementById(id)?.innerText || "")
    .filter(Boolean)
    .join(" ");
  const isRadio = element instanceof HTMLInputElement && element.type === "radio";
  return (isRadio ? fieldsetLabel || labelledBy || "" : associatedLabel || fieldsetLabel || labelledBy || "").trim();
}

function isVisible(element: HTMLElement): boolean {
  const style = getComputedStyle(element);
  return style.display !== "none" && style.visibility !== "hidden" &&
    element.getBoundingClientRect().width > 0 && element.getBoundingClientRect().height > 0;
}

function setValue(element: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, value: string): boolean {
  if (element instanceof HTMLSelectElement) {
    const option = Array.from(element.options).find((candidate) =>
      normalizeQuestion(candidate.text) === normalizeQuestion(value) ||
      normalizeQuestion(candidate.value) === normalizeQuestion(value)
    );
    if (!option) return false;
    element.value = option.value;
  } else {
    const prototype = element instanceof HTMLInputElement
      ? HTMLInputElement.prototype
      : HTMLTextAreaElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value")?.set?.call(element, value);
  }
  element.dispatchEvent(new Event("input", { bubbles: true }));
  element.dispatchEvent(new Event("change", { bubbles: true }));
  return element.value === value || (element instanceof HTMLSelectElement && element.value !== "");
}

function findApplicationForm(): HTMLElement | null {
  const forms = Array.from(document.querySelectorAll<HTMLFormElement>("form"));
  return forms.find((form) => isVisible(form) && (
    /apply|application/i.test(`${form.id} ${form.className} ${form.getAttribute("data-testid") || ""} ${form.getAttribute("data-automation-id") || ""} ${form.getAttribute("data-test") || ""}`) ||
    (form.querySelector("input[type='email']") && form.querySelector("input[type='file']"))
  )) || findAshbyApplication();
}

// Ashby lays out its application page without a <form> element.
function findAshbyApplication(): HTMLElement | null {
  if (location.hostname !== "jobs.ashbyhq.com" || !/\/application\/?$/.test(location.pathname)) return null;
  const email = document.querySelector<HTMLInputElement>("input[type='email']");
  return email && isVisible(email) && document.querySelector("input[type='file']") ? document.body : null;
}

type VisibleControl = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
interface FieldDescription {
  field: FillField;
  controls: VisibleControl[];
}

interface ChallengeAssessment {
  state: "none" | "captcha" | "blocked";
  message: string;
}

const PROVIDER_FRAME_SELECTOR = [
  'iframe[src*="recaptcha" i]',
  'iframe[src*="hcaptcha" i]',
  'iframe[src*="arkoselabs" i]',
  'iframe[title*="captcha" i]',
].join(", ");
const CAPTCHA_REGION_SELECTOR = [
  '[id*="captcha" i]',
  '[class*="captcha" i]',
  "[data-sitekey]",
].join(", ");

function assessChallenge(form: HTMLElement | null): ChallengeAssessment {
  const captchaPresent = document.querySelector(PROVIDER_FRAME_SELECTOR) !== null ||
    document.querySelector(CAPTCHA_REGION_SELECTOR) !== null ||
    document.querySelector('script[src*="captcha" i], script[src*="recaptcha" i]') !== null;
  const visibleNotices = Array.from(document.querySelectorAll<HTMLElement>(
    'h1, [role="alert"], [role="dialog"], [aria-modal="true"], main',
  )).filter(isVisible);
  const siteBlockNotice = visibleNotices.some((notice) =>
    CareerCopilotChallenge.isSiteBlockText(notice.innerText || ""),
  );
  const pageBlockText = !form && CareerCopilotChallenge.isSiteBlockText(
    `${document.title} ${document.body?.innerText || ""}`,
  );
  const state = CareerCopilotChallenge.classify({
    captchaPresent,
    siteBlock: siteBlockNotice || pageBlockText,
  });

  if (state === "blocked") {
    return {
      state,
      message: "A site-level bot block or interstitial is preventing normal form use. Career Copilot stopped without interacting with it. Resolve it yourself before continuing.",
    };
  }
  if (state === "captcha") {
    return {
      state,
      message: "A CAPTCHA is present. Career Copilot will fill ordinary visible application fields only. Complete the CAPTCHA yourself, then review and submit manually.",
    };
  }
  return { state, message: "" };
}

function isCaptchaControl(control: VisibleControl): boolean {
  const identifyingText = [
    fieldLabel(control),
    questionLabel(control),
    control.getAttribute("autocomplete") || "",
  ].join(" ").toLowerCase();
  return CareerCopilotChallenge.isChallengeField({
    identifyingText,
    insideCaptchaRegion: Boolean(control.closest(CAPTCHA_REGION_SELECTOR)),
  });
}

function describeVisibleFields(form: HTMLElement): FieldDescription[] {
  const descriptions: FieldDescription[] = [];
  const controls = Array.from(form.querySelectorAll<VisibleControl>(
    "input:not([type]), input[type='text'], input[type='email'], input[type='tel'], input[type='url'], textarea, select, input[type='radio'], input[type='checkbox']",
  )).filter((control) => {
    const readOnly = control instanceof HTMLInputElement || control instanceof HTMLTextAreaElement
      ? control.readOnly
      : false;
    return isVisible(control) && !control.disabled && !readOnly && !isCaptchaControl(control);
  });
  const radioGroups = new Map<string, HTMLInputElement[]>();

  controls.forEach((control, index) => {
    if (control instanceof HTMLInputElement && control.type === "radio") {
      const question = questionLabel(control);
      if (!question) return;
      const group = radioGroups.get(question) || [];
      group.push(control);
      radioGroups.set(question, group);
      return;
    }
    if (control instanceof HTMLInputElement && control.type === "checkbox") {
      if (!control.checked) {
        descriptions.push({
          field: { id: String(index), kind: "checkbox", label: fieldLabel(control), question: questionLabel(control) },
          controls: [control],
        });
      }
      return;
    }
    if (control.value.trim()) return;
    descriptions.push({
      field: {
        id: String(index),
        kind: control instanceof HTMLSelectElement ? "select" : "text",
        label: fieldLabel(control),
        question: questionLabel(control),
        options: control instanceof HTMLSelectElement
          ? Array.from(control.options).flatMap((option) => [option.text, option.value])
          : undefined,
      },
      controls: [control],
    });
  });

  for (const [question, radios] of radioGroups) {
    if (radios.some((radio) => radio.checked)) continue;
    descriptions.push({
      field: {
        id: `radio-${descriptions.length}`,
        kind: "radio",
        label: "",
        question,
        options: radios.flatMap((radio) => [radio.labels?.[0]?.innerText || "", radio.value]),
      },
      controls: radios,
    });
  }
  return descriptions;
}

function requestFillValues(fields: FillField[]): Promise<Record<string, string>> {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendMessage({ type: "GET_FILL_VALUES", fields }, (response) => {
      const error = chrome.runtime.lastError;
      if (error) reject(new Error(error.message));
      else if (!response?.success) reject(new Error(response?.error || "Could not retrieve fill values."));
      else resolve(response.values || {});
    });
  });
}

function styleBannerButton(button: HTMLButtonElement, variant: "primary" | "secondary"): void {
  const primary = variant === "primary";
  Object.assign(button.style, {
    padding: "8px 14px",
    minHeight: "38px",
    border: primary ? "2px solid #00d9a5" : "2px solid #60a5fa",
    borderRadius: "6px",
    background: primary ? "#00d9a5" : "#2563eb",
    color: primary ? "#0f172a" : "#ffffff",
    font: "600 14px system-ui",
    cursor: "pointer",
    outline: "3px solid transparent",
    outlineOffset: "2px",
  });
  button.addEventListener("focus", () => {
    button.style.outlineColor = "#ffffff";
    button.style.boxShadow = "0 0 0 5px #1a1a2e";
  });
  button.addEventListener("blur", () => {
    button.style.outlineColor = "transparent";
    button.style.boxShadow = "none";
  });
  button.addEventListener("mouseenter", () => {
    button.style.filter = "brightness(1.12)";
  });
  button.addEventListener("mouseleave", () => {
    button.style.filter = "none";
  });
}

function showFillBanner(hasResume: boolean): void {
  const existingBanner = document.getElementById("cc-fill-banner");
  if (existingBanner) {
    const savedResumeButton = existingBanner.querySelector<HTMLButtonElement>(".cc-attach-resume");
    if (savedResumeButton) savedResumeButton.hidden = !hasResume;
    return;
  }
  if (!findApplicationForm()) return;
  const banner = document.createElement("aside");
  banner.id = "cc-fill-banner";
  banner.innerHTML = '<span>Career Copilot</span><span class="cc-status">Ready to fill</span><button type="button" class="cc-fill">Fill visible step</button><button type="button" class="cc-attach-resume">Attach saved resume</button><button type="button" class="cc-resume">Choose resume</button>';
  Object.assign(banner.style, {
    position: "fixed", inset: "0 0 auto", zIndex: "2147483647", display: "flex",
    alignItems: "center", flexWrap: "wrap", gap: "12px", padding: "10px 16px", color: "#fff",
    background: "#1a1a2e", font: "14px system-ui"
  });
  const status = banner.querySelector<HTMLElement>(".cc-status")!;
  Object.assign(status.style, { color: "#ffffff", flex: "1 1 180px" });
  const button = banner.querySelector<HTMLButtonElement>(".cc-fill")!;
  styleBannerButton(button, "primary");
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      const response = await fillForm();
      const challenge = assessChallenge(findApplicationForm());
      const fillSummary = `Filled ${response.result.filled.length} fields. Review before submitting.`;
      banner.querySelector(".cc-status")!.textContent = challenge.state === "captcha"
        ? `${fillSummary} ${challenge.message}`
        : fillSummary;
    } catch (error) {
      banner.querySelector(".cc-status")!.textContent = (error as Error).message;
    } finally {
      button.disabled = false;
    }
  });
  const resumeButton = banner.querySelector<HTMLButtonElement>(".cc-resume")!;
  styleBannerButton(resumeButton, "secondary");
  const savedResumeButton = banner.querySelector<HTMLButtonElement>(".cc-attach-resume")!;
  savedResumeButton.hidden = !hasResume;
  styleBannerButton(savedResumeButton, "secondary");
  savedResumeButton.addEventListener("click", async () => {
    savedResumeButton.disabled = true;
    try {
      const currentForm = findApplicationForm();
      const challenge = assessChallenge(currentForm);
      if (challenge.state === "blocked") throw new Error(challenge.message);
      if (!currentForm) throw new Error("No application form was found on this page.");
      const response = await chrome.runtime.sendMessage({ type: "GET_RESUME_FOR_ATTACH" });
      if (!response?.success || !response.resume) {
        throw new Error(response?.error || "Could not retrieve the saved resume.");
      }

      const form = findApplicationForm();
      if (!form) throw new Error("The application form changed. Use the site's upload control.");
      const inputs = Array.from(form.querySelectorAll<HTMLInputElement>("input[type='file']"));
      const labelledInputs = inputs.filter((input) =>
        /\b(resume|curriculum vitae|cv)\b/i.test(fieldLabel(input)),
      );
      const input = labelledInputs.length === 1
        ? labelledInputs[0]
        : labelledInputs.length === 0 && inputs.length === 1 ? inputs[0] : null;
      if (!input) {
        throw new Error("The resume field is ambiguous. Use the site's upload control and native file picker.");
      }

      const extension = response.resume.name.toLowerCase().split(".").pop() || "";
      const acceptedTypes = input.accept.toLowerCase().split(",").map((value) => value.trim()).filter(Boolean);
      if (acceptedTypes.length > 0 && !acceptedTypes.some((accepted) =>
        accepted === `.${extension}`
        || accepted === response.resume.type.toLowerCase()
        || accepted.endsWith("/*") && response.resume.type.toLowerCase().startsWith(accepted.slice(0, -1))
      )) {
        throw new Error("This application field does not accept the saved file type. Use its upload control instead.");
      }

      const binary = atob(response.resume.contentBase64);
      const bytes = new Uint8Array(binary.length);
      for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index);
      }
      const file = new File([bytes], response.resume.name, { type: response.resume.type });
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      if (input.files?.length !== 1 || input.files[0].name !== file.name || input.files[0].size !== file.size) {
        throw new Error("The browser or application rejected the saved resume. Use the site's upload control.");
      }
      banner.querySelector(".cc-status")!.textContent = `Attached ${file.name}. Review the application; nothing was submitted.`;
    } catch (error) {
      banner.querySelector(".cc-status")!.textContent = `${(error as Error).message} No application was submitted.`;
    } finally {
      savedResumeButton.disabled = false;
    }
  });
  resumeButton.addEventListener("click", () => {
    const form = findApplicationForm();
    const inputs = form
      ? Array.from(form.querySelectorAll<HTMLInputElement>("input[type='file']"))
      : [];
    const labelled = inputs.filter((input) => /\b(resume|curriculum vitae|cv)\b/i.test(fieldLabel(input)));
    const input = labelled.length === 1 ? labelled[0] : inputs.length === 1 ? inputs[0] : null;
    if (!input) {
      banner.querySelector(".cc-status")!.textContent = "Choose a resume using the application's upload control.";
      return;
    }
    input.addEventListener("change", () => {
      const file = input.files?.[0];
      banner.querySelector(".cc-status")!.textContent = file
        ? `Selected ${file.name}. Review before submitting.`
        : "No file selected. Use the application's upload control if needed.";
    }, { once: true });
    input.click();
    banner.querySelector(".cc-status")!.textContent = "If the file picker is blocked, use the application's upload control.";
  });
  document.body.prepend(banner);
}

async function fillForm(): Promise<{ success: boolean; result: { filled: FillItem[]; skipped: FillItem[] } }> {
  const form = findApplicationForm();
  const challenge = assessChallenge(form);
  if (CareerCopilotChallenge.shouldStopFill(challenge.state)) {
    throw new Error(challenge.message);
  }
  if (!form) {
    throw new Error("No application form was found on this page.");
  }
  const descriptions = describeVisibleFields(form);
  const values = await requestFillValues(descriptions.map(({ field }) => field));
  const updatedChallenge = assessChallenge(findApplicationForm());
  if (CareerCopilotChallenge.shouldStopFill(updatedChallenge.state)) {
    throw new Error(updatedChallenge.message);
  }
  const filled: FillItem[] = [];
  const skipped: FillItem[] = [];
  for (const description of descriptions) {
    const value = values[description.field.id];
    if (!value) continue;
    if (description.field.kind === "radio") {
      const matches = description.controls.filter((control) =>
        control instanceof HTMLInputElement && (
          normalizeQuestion(control.labels?.[0]?.innerText || "") === normalizeQuestion(value) ||
          normalizeQuestion(control.value) === normalizeQuestion(value)
        )
      );
      if (matches.length !== 1) {
        skipped.push({ label: description.field.question });
        continue;
      }
      const radio = matches[0] as HTMLInputElement;
      radio.checked = true;
      radio.dispatchEvent(new Event("input", { bubbles: true }));
      radio.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (description.field.kind === "checkbox") {
      const checkbox = description.controls[0] as HTMLInputElement;
      checkbox.checked = true;
      checkbox.dispatchEvent(new Event("input", { bubbles: true }));
      checkbox.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (!setValue(description.controls[0], value)) {
      skipped.push({ label: description.field.label || description.field.question });
      continue;
    }
    filled.push({ label: description.field.label || description.field.question });
  }
  return { success: true, result: { filled, skipped } };
}

chrome.runtime.onMessage.addListener((request, _sender, sendResponse) => {
  if (request.type === "PROFILE_UNLOCKED") {
    showFillBanner(Boolean(request.hasResume));
    sendResponse({ success: true });
    return false;
  }
  if (request.type === "FILL") {
    fillForm().then(sendResponse).catch((error: Error) =>
      sendResponse({ success: false, error: error.message })
    );
    return true;
  }
  if (request.type === "EXTRACT_JOB_DATA") {
    sendResponse({
      success: true,
      job: {
        title: document.title,
        company: location.hostname,
        location: "",
        type: "unknown",
        url: location.href
      }
    });
  }
  return false;
});

chrome.runtime.sendMessage({ type: "GET_STATUS" }, (response) => {
  if (chrome.runtime.lastError) return;
  if (!response?.hasProfile) return;
  const hasResume = Boolean(response.hasResume);
  showFillBanner(hasResume);
  if (location.hostname !== "jobs.ashbyhq.com" || document.getElementById("cc-fill-banner")) return;
  // Ashby renders the application after page load or a tab switch.
  const observer = new MutationObserver(() => {
    showFillBanner(hasResume);
    if (document.getElementById("cc-fill-banner")) observer.disconnect();
  });
  observer.observe(document.body, { childList: true, subtree: true });
});

