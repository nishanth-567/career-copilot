// Greenhouse content script
const GREENHOUSE_CONFIG: any = {
  selectors: {
    form: "form#apply_form, form.application_form",
    submit: "button[type='submit']#submit_app, button[data-testid='submit-application']",
    firstName: ["#first_name", "input[name='first_name']", "input[id*='first_name']"],
    lastName: ["#last_name", "input[name='last_name']", "input[id*='last_name']"],
    email: ["#email", "input[name='email']", "input[type='email']"],
    phone: ["#phone", "input[name='phone']", "input[type='tel']"],
    linkedin: ["#linkedin", "input[name*='linkedin']", "input[placeholder*='linkedin']"],
    github: ["#github", "input[name*='github']", "input[placeholder*='github']"],
    portfolio: ["#portfolio", "input[name*='portfolio']", "input[placeholder*='portfolio']"],
    resume: ["input[type='file'][name*='resume']", "input[type='file'][id*='resume']", "input[type='file'][accept*='pdf']"],
    coverLetter: ["input[type='file'][name*='cover']", "input[type='file'][name*='letter']"],
    address: ["#address", "input[name*='address']", "textarea[name*='address']"],
    city: ["#city", "input[name*='city']"],
    state: ["#state", "input[name*='state']", "select[name*='state']"],
    zip: ["#zip", "input[name*='zip']", "input[name*='postal']"],
    country: ["#country", "select[name*='country']", "input[name*='country']"],
    workAuth: ["input[name*='work_auth']", "select[name*='work_auth']", "input[name*='authorized']"],
    visaStatus: ["select[name*='visa']", "input[name*='visa']", "select[name*='immigration']"],
    salary: ["input[name*='salary']", "input[name*='compensation']", "input[placeholder*='salary']"],
    noticePeriod: ["input[name*='notice']", "select[name*='notice']"],
    gender: ["select[name*='gender']", "input[name*='gender']"],
    ethnicity: ["select[name*='ethnicity']", "input[name*='ethnicity']", "select[name*='race']"],
    veteran: ["select[name*='veteran']", "input[name*='veteran']"],
    disability: ["select[name*='disability']", "input[name*='disability']"],
    pronouns: ["input[name*='pronoun']", "select[name*='pronoun']"],
    customQuestions: ".application_question, .field_with_errors, [data-testid*='question']"
  },
  fileUpload: {
    selector: "input[type='file']",
    multiple: false
  }
};

interface FillResult {
  filled: any[];
  skipped: { label: string; reason: string }[];
  confidence: number;
}

let fillBanner: HTMLElement | null = null;
let profile: any = null;

function init(): void {
  console.log("[Career Copilot] Greenhouse content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile) {
      console.log("[Career Copilot] No profile found");
      return;
    }
    
    if (!isApplicationPage()) {
      return;
    }
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/") && 
         (window.location.pathname.includes("/apply") || 
          document.querySelector("form#apply_form") !== null ||
          document.querySelector("form.application_form") !== null);
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      const form = document.querySelector("form#apply_form, form.application_form");
      if (form) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function createFillBanner(): void {
  if (fillBanner) return;
  
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot");
  document.body.prepend(fillBanner);

  (fillBanner.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner.querySelector("#cc-review-btn") as HTMLButtonElement)?.addEventListener("click", handleReview);
  (fillBanner.querySelector("#cc-clear-btn") as HTMLButtonElement)?.addEventListener("click", handleClear);
  (fillBanner.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

async function handleFill(): Promise<void> {
  const btn = fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement;
  if (!btn) return;
  
  btn.disabled = true;
  btn.textContent = "Filling...";
  updateStatus("Filling form...");

  try {
    const result = await fillForm();
    updateBanner(result);
    updateStatus("Filled: " + result.filled.length + ", Skipped: " + result.skipped.length);
    
    const reviewBtn = fillBanner?.querySelector("#cc-review-btn") as HTMLButtonElement;
    const clearBtn = fillBanner?.querySelector("#cc-clear-btn") as HTMLButtonElement;
    if (reviewBtn) reviewBtn.style.display = "inline-block";
    if (clearBtn) clearBtn.style.display = "inline-block";
    
  } catch (error) {
    console.error("[Career Copilot] Fill error:", error);
    updateStatus("Error filling form");
    alert("Error filling form: " + (error as Error).message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Fill Form";
    }
  }
}

async function fillForm(): Promise<any> {
  const loadedProfile = await loadProfile();
  if (!loadedProfile) {
    throw new Error("No profile loaded");
  }

  const result = await mapFields(GREENHOUSE_CONFIG, loadedProfile);
  const { mappings, skipped } = result;
  
  const filled: any[] = [];
  for (const [key, mapping] of Array.from(mappings.entries())) {
    try {
      await fillField(mapping.field, mapping.value, mapping.type);
      filled.push({ key, label: mapping.label, value: mapping.value });
    } catch (error) {
      console.error("Failed to fill " + mapping.label + ":", error);
    }
  }

  return { filled, skipped, confidence: filled.length / (filled.length + skipped.length) };
}

function fillField(element: HTMLElement, value: string | File, type: string): Promise<void> {
  return new Promise((resolve: () => void, reject: (err: Error) => void) => {
    try {
      if (type === "file") {
        resolve();
        return;
      }

      if (element instanceof HTMLSelectElement) {
        const option = Array.from(element.options).find((opt: HTMLOptionElement) => 
          opt.value.toLowerCase() === String(value).toLowerCase() ||
          opt.text.toLowerCase().includes(String(value).toLowerCase())
        );
        if (option) {
          element.value = option.value;
        } else {
          const opt = Array.from(element.options).find((opt: HTMLOptionElement) => 
            opt.text.toLowerCase().includes(String(value).toLowerCase())
          );
          if (opt) element.value = opt.value;
        }
      } else if (element instanceof HTMLTextAreaElement) {
        element.value = String(value);
      } else if (element instanceof HTMLInputElement) {
        element.value = String(value);
      } else {
        element.textContent = String(value);
      }

      element.dispatchEvent(new Event("input", { bubbles: true }));
      element.dispatchEvent(new Event("change", { bubbles: true }));
      element.dispatchEvent(new Event("blur", { bubbles: true }));
      
      resolve();
    } catch (error) {
      reject(error);
    }
  });
}

function updateBanner(result: any): void {
  const statusEl = fillBanner?.querySelector(".cc-status");
  if (statusEl) {
    statusEl.textContent = "✅ " + result.filled.length + " filled • ⚠️ " + result.skipped.length + " skipped";
    statusEl.style.color = result.skipped.length > 0 ? "#ffb800" : "#00d9a5";
  }
}

function updateStatus(message: string): void {
  const statusEl = fillBanner?.querySelector(".cc-status");
  if (statusEl) statusEl.textContent = message;
}

function highlightFields(result: any): void {
  // Add visual indicators to filled/skipped fields
}

function handleReview(): void {
  console.log("Review clicked");
}

function handleClear(): void {
  console.log("Clear clicked");
}

async function handleMessage(request: any, sender: any, sendResponse: (response: any) => void): Promise<boolean> {
  switch (request.type) {
    case "FILL":
      try {
        const result = await fillForm();
        updateBanner(result);
        updateStatus("Filled: " + result.filled.length + ", Skipped: " + result.skipped.length);
        sendResponse({ success: true, result });
      } catch (error) {
        sendResponse({ success: false, error: (error as Error).message });
      }
      break;
    case "GET_STATUS":
      sendResponse({ hasProfile: !!profile });
      break;
  }
  return true;
}

async function loadProfile(): Promise<any> {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage({ type: "GET_PROFILE" }, (response: any) => {
      resolve(response?.profile || null);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/") && 
         (window.location.pathname.includes("/apply") || 
          document.querySelector("form#apply_form") !== null ||
          document.querySelector("form.application_form") !== null);
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
      <button id="cc-review-btn" class="cc-btn cc-btn-secondary" style="display:none">Review Filled</button>
      <button id="cc-clear-btn" class="cc-btn cc-btn-secondary" style="display:none">Clear</button>
      <button id="cc-close-btn" class="cc-btn cc-btn-ghost">✕</button>
    </div>
    <style>
      #cc-fill-banner { position: fixed; top: 0; left: 0; right: 0; z-index: 999999; background: #1a1a2e; color: #eee; padding: 12px 20px; border-bottom: 2px solid #0f3460; box-shadow: 0 4px 20px rgba(0,0,0,0.3); font-family: system-ui, -apple-system, sans-serif; }
      .cc-banner-content { max-width: 1200px; margin: 0 auto; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
      .cc-logo { font-weight: 700; color: #00d9a5; }
      .cc-status { color: #aaa; font-size: 14px; }
      .cc-btn { padding: 8px 16px; border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer; border: none; transition: all 0.2s; }
      .cc-btn-primary { background: #00d9a5; color: #1a1a2e; }
      .cc-btn-primary:hover { background: #00ffcc; transform: translateY(-1px); }
      .cc-btn-secondary { background: #0f3460; color: #00d9a5; border: 1px solid #00d9a5; }
      .cc-btn-secondary:hover { background: #1a4a80; }
      .cc-btn-ghost { background: transparent; color: #888; border: none; padding: 4px 8px; }
      .cc-filled-input { border: 2px solid #00d9a5 !important; background: #f0fff9; }
      .cc-needs-review-input { border: 2px dashed #ffb800 !important; background: #fffbf0; }
      .cc-failed-input { border: 2px solid #ff4757 !important; background: #fff0f0; }
      [data-cc-tooltip] { position: relative; }
      [data-cc-tooltip]::after { content: attr(data-cc-tooltip); position: absolute; bottom: 100%; left: 0; background: #333; color: #fff; padding: 4px 8px; border-radius: 4px; font-size: 11px; white-space: nowrap; opacity: 0; pointer-events: none; transition: opacity 0.2s; }
      [data-cc-tooltip]:hover::after { opacity: 1; }
    </style>
  `;
}

function init(): void {
  console.log("[Career Copilot] Greenhouse content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile) {
      console.log("[Career Copilot] No profile found");
      return;
    }
    
    if (!isApplicationPage()) {
      return;
    }
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function createFillBanner(): void {
  if (fillBanner) return;
  
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot");
  document.body.prepend(fillBanner);

  (fillBanner.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner.querySelector("#cc-review-btn") as HTMLButtonElement)?.addEventListener("click", handleReview);
  (fillBanner.querySelector("#cc-clear-btn") as HTMLButtonElement)?.addEventListener("click", handleClear);
  (fillBanner.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      const form = document.querySelector("form#apply_form, form.application_form");
      if (form) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/") && 
         (window.location.pathname.includes("/apply") || 
          document.querySelector("form#apply_form") !== null ||
          document.querySelector("form.application_form") !== null);
}

function updateBanner(result: any): void {
  const statusEl = fillBanner?.querySelector(".cc-status");
  if (statusEl) {
    statusEl.textContent = "✅ " + result.filled.length + " filled • ⚠️ " + result.skipped.length + " skipped";
    statusEl.style.color = result.skipped.length > 0 ? "#ffb800" : "#00d9a5";
  }
}

function updateStatus(message: string): void {
  const statusEl = fillBanner?.querySelector(".cc-status");
  if (statusEl) statusEl.textContent = message;
}

function handleReview(): void {
  console.log("Review clicked");
}

function handleClear(): void {
  console.log("Clear clicked");
}

async function handleMessage(request: any, sender: any, sendResponse: (response: any) => void): Promise<boolean> {
  switch (request.type) {
    case "FILL":
      try {
        const result = await fillForm();
        updateBanner(result);
        updateStatus("Filled: " + result.filled.length + ", Skipped: " + result.skipped.length);
        sendResponse({ success: true, result });
      } catch (error) {
        sendResponse({ success: false, error: (error as Error).message });
      }
      break;
    case "GET_STATUS":
      sendResponse({ hasProfile: !!profile });
      break;
  }
  return true;
}

async function loadProfile(): Promise<any> {
  return new Promise((resolve: (value: any) => void) => {
    chrome.runtime.sendMessage({ type: "GET_PROFILE" }, (response: any) => {
      resolve(response?.profile || null);
    });
  });
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
      <button id="cc-review-btn" class="cc-btn cc-btn-secondary" style="display:none">Review Filled</button>
      <button id="cc-clear-btn" class="cc-btn cc-btn-secondary" style="display:none">Clear</button>
      <button id="cc-close-btn" class="cc-btn cc-btn-ghost">✕</button>
    </div>
    <style>
      #cc-fill-banner { position: fixed; top: 0; left: 0; right: 0; z-index: 999999; background: #1a1a2e; color: #eee; padding: 12px 20px; border-bottom: 2px solid #0f3460; box-shadow: 0 4px 20px rgba(0,0,0,0.3); font-family: system-ui, -apple-system, sans-serif; }
      .cc-banner-content { max-width: 1200px; margin: 0 auto; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
      .cc-logo { font-weight: 700; color: #00d9a5; }
      .cc-status { color: #aaa; font-size: 14px; }
      .cc-btn { padding: 8px 16px; border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer; border: none; transition: all 0.2s; }
      .cc-btn-primary { background: #00d9a5; color: #1a1a2e; }
      .cc-btn-primary:hover { background: #00ffcc; transform: translateY(-1px); }
      .cc-btn-secondary { background: #0f3460; color: #00d9a5; border: 1px solid #00d9a5; }
      .cc-btn-secondary:hover { background: #1a4a80; }
      .cc-btn-ghost { background: transparent; color: #888; border: none; padding: 4px 8px; }
      .cc-filled-input { border: 2px solid #00d9a5 !important; background: #f0fff9; }
      .cc-needs-review-input { border: 2px dashed #ffb800 !important; background: #fffbf0; }
      .cc-failed-input { border: 2px solid #ff4757 !important; background: #fff0f0; }
      [data-cc-tooltip] { position: relative; }
      [data-cc-tooltip]::after { content: attr(data-cc-tooltip); position: absolute; bottom: 100%; left: 0; background: #333; color: #fff; padding: 4px 8px; border-radius: 4px; font-size: 11px; white-space: nowrap; opacity: 0; pointer-events: none; transition: opacity 0.2s; }
      [data-cc-tooltip]:hover::after { opacity: 1; }
    </style>
  `;
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => init());
} else {
  init();
}

function init(): void {
  console.log("[Career Copilot] Greenhouse content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile) {
      console.log("[Career Copilot] No profile found");
      return;
    }
    
    if (!isApplicationPage()) {
      return;
    }
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}