// LinkedIn content script
const LINKEDIN_CONFIG: any = {
  selectors: {
    form: "form.jobs-apply-form, form.artdeco-card",
    submit: "button[aria-label='Submit application'], button.jobs-apply-button",
    firstName: ["input[name='firstName']", "input[id*='firstName']"],
    lastName: ["input[name='lastName']", "input[id*='lastName']"],
    email: ["input[type='email']", "input[name='email']"],
    phone: ["input[type='tel']", "input[name='phone']"],
    linkedin: [],
    github: [],
    portfolio: [],
    resume: ["input[type='file'][accept*='pdf']", "input[type='file'][name*='resume']"],
    coverLetter: ["input[type='file'][name*='cover']"],
    address: [],
    city: [],
    state: [],
    zip: [],
    country: [],
    workAuth: ["select[name*='workAuth']", "select[name*='visa']"],
    visaStatus: ["select[name*='visa']", "select[name*='workAuth']"],
    salary: ["input[name*='salary']"],
    noticePeriod: [],
    gender: [],
    ethnicity: [],
    veteran: [],
    disability: [],
    pronouns: [],
    customQuestions: ".fb-dash-form-element, .artdeco-text-input--input"
  },
  fileUpload: { selector: "input[type='file']", multiple: true }
};

interface FillResult { filled: any[]; skipped: any[]; confidence: number; }

let fillBanner: HTMLElement | null = null;
let profile: any = null;

function init(): void {
  console.log("[Career Copilot] LinkedIn content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile || !isApplicationPage()) return;
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/apply") || 
         document.querySelector("form.jobs-apply-form") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      if (document.querySelector("form.jobs-apply-form, form.artdeco-card")) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function createFillBanner(): void {
  if (fillBanner) return;
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot (LinkedIn)");
  document.body.prepend(fillBanner);
  (fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner?.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

async function handleFill(): Promise<void> {
  const btn = fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement;
  if (!btn) return;
  btn.disabled = true; btn.textContent = "Filling...";
  updateStatus("Filling form...");
  try {
    const result = await fillForm();
    updateBanner(result);
    updateStatus("Filled: " + result.filled.length + ", Skipped: " + result.skipped.length);
  } catch (error) {
    updateStatus("Error filling form");
    alert("Error filling form: " + (error as Error).message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "Fill Form"; }
  }
}

async function fillForm(): Promise<any> {
  const loadedProfile = await loadProfile();
  if (!loadedProfile) throw new Error("No profile loaded");
  
  const result = await mapFields(LINKEDIN_CONFIG, loadedProfile);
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
      if (type === "file") { resolve(); return; }
      if (element instanceof HTMLSelectElement) {
        const option = Array.from(element.options).find((opt: HTMLOptionElement) => opt.value.toLowerCase() === String(value).toLowerCase() || opt.text.toLowerCase().includes(String(value).toLowerCase()));
        if (option) element.value = option.value;
        else { const opt = Array.from(element.options).find((opt: HTMLOptionElement) => opt.text.toLowerCase().includes(String(value).toLowerCase())); if (opt) element.value = opt.value; }
      } else if (element instanceof HTMLTextAreaElement) { element.value = String(value); }
      else if (element instanceof HTMLInputElement) { element.value = String(value); }
      else { element.textContent = String(value); }
      element.dispatchEvent(new Event("input", { bubbles: true }));
      element.dispatchEvent(new Event("change", { bubbles: true }));
      element.dispatchEvent(new Event("blur", { bubbles: true }));
      resolve();
    } catch (error) { reject(error); }
  });
}

function updateBanner(result: any) { const statusEl = fillBanner?.querySelector(".cc-status"); if (statusEl) { statusEl.textContent = "✅ " + result.filled.length + " filled • ⚠️ " + result.skipped.length + " skipped"; statusEl.style.color = result.skipped.length > 0 ? "#ffb800" : "#00d9a5"; } }
function updateStatus(message: string) { const statusEl = fillBanner?.querySelector(".cc-status"); if (statusEl) statusEl.textContent = message; }

async function loadProfile(): Promise<any> {
  return new Promise((resolve: (value: any) => void) => {
    chrome.runtime.sendMessage({ type: "GET_PROFILE" }, (r: any) => resolve(r?.profile || null));
  });
}

function handleMessage(request: any, sender: any, sendResponse: (response: any) => void): boolean {
  switch (request.type) {
    case "FILL":
      fillForm().then((r: any) => { sendResponse({ success: true, result: r }); }).catch((e: Error) => sendResponse({ success: false, error: e.message })); break;
    case "GET_STATUS": sendResponse({ hasProfile: true }); break;
  }
  return true;
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/apply") || document.querySelector("form.jobs-apply-form") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      if (document.querySelector("form.jobs-apply-form, form.artdeco-card")) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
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
    </style>
  `;
}

if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", () => init()); } else { init(); }

function init(): void {
  console.log("[Career Copilot] LinkedIn content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile || !isApplicationPage()) return;
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/apply") || document.querySelector("form.jobs-apply-form") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      if (document.querySelector("form.jobs-apply-form, form.artdeco-card")) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function createFillBanner(): void {
  if (fillBanner) return;
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot (LinkedIn)");
  document.body.prepend(fillBanner);
  (fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner?.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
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
    </style>
  `;
}

if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", () => init()); } else { init(); }

function init(): void {
  console.log("[Career Copilot] LinkedIn content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile || !isApplicationPage()) return;
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/apply") || document.querySelector("form.jobs-apply-form") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      if (document.querySelector("form.jobs-apply-form, form.artdeco-card")) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function createFillBanner(): void {
  if (fillBanner) return;
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot (LinkedIn)");
  document.body.prepend(fillBanner);
  (fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner?.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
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
    </style>
  `;
}

if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", () => init()); } else { init(); }

function init(): void {
  console.log("[Career Copilot] LinkedIn content script loaded");
  
  loadProfile().then((loadedProfile: any) => {
    profile = loadedProfile;
    if (!profile || !isApplicationPage()) return;
    
    waitForForm().then(() => {
      createFillBanner();
      chrome.runtime.onMessage.addListener(handleMessage);
    });
  });
}

function isApplicationPage(): boolean {
  return window.location.pathname.includes("/jobs/apply") || document.querySelector("form.jobs-apply-form") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise((resolve: () => void) => {
    const check = (): void => {
      if (document.querySelector("form.jobs-apply-form, form.artdeco-card")) resolve();
      else setTimeout(check, 500);
    };
    check();
  }
}

function createFillBanner(): void {
  if (fillBanner) return;
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = getBannerHTML("Career Copilot (LinkedIn)");
  document.body.prepend(fillBanner);
  (fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement)?.addEventListener("click", handleFill);
  (fillBanner?.querySelector("#cc-close-btn") as HTMLButtonElement)?.addEventListener("click", () => fillBanner?.remove());
}

function getBannerHTML(title: string): string {
  return `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 ${title}</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Form</button>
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
    </style>
  `;
}

if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", () => init()); } else { init(); }