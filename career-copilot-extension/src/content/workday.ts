// Workday content script - handles iframe and multi-step forms
const WORKDAY_CONFIG: any = {
  selectors: {
    form: "div[data-automation-id='applyFlow'] iframe, form[data-automation-id='applyForm']",
    submit: "button[data-automation-id='submitButton']",
    firstName: ["input[data-automation-id='firstName']", "input[name='firstName']"],
    lastName: ["input[data-automation-id='lastName']", "input[name='lastName']"],
    email: ["input[data-automation-id='email']", "input[type='email']"],
    phone: ["input[data-automation-id='phone']", "input[type='tel']"],
    linkedin: ["input[data-automation-id='linkedin']", "input[name='linkedin']"],
    github: ["input[data-automation-id='github']", "input[name='github']"],
    portfolio: ["input[data-automation-id='portfolio']", "input[name='portfolio']"],
    resume: ["input[data-automation-id='resume']", "input[type='file'][data-automation-id*='resume']"],
    coverLetter: ["input[data-automation-id='coverLetter']", "input[type='file'][data-automation-id*='cover']"],
    address: ["input[data-automation-id='address']", "textarea[data-automation-id='address']"],
    city: ["input[data-automation-id='city']"],
    state: ["input[data-automation-id='state']", "select[data-automation-id='state']"],
    zip: ["input[data-automation-id='postalCode']", "input[name='zip']"],
    country: ["select[data-automation-id='country']"],
    workAuth: ["select[data-automation-id='workAuth']", "input[data-automation-id='workAuth']"],
    visaStatus: ["select[data-automation-id='visaStatus']", "input[data-automation-id='visaStatus']"],
    salary: ["input[data-automation-id='salary']", "input[data-automation-id='compensation']"],
    noticePeriod: ["input[data-automation-id='noticePeriod']", "select[data-automation-id='noticePeriod']"],
    gender: ["select[data-automation-id='gender']"],
    ethnicity: ["select[data-automation-id='ethnicity']", "select[data-automation-id='race']"],
    veteran: ["select[data-automation-id='veteranStatus']"],
    disability: ["select[data-automation-id='disabilityStatus']"],
    pronouns: ["input[data-automation-id='pronouns']"],
    customQuestions: "[data-automation-id*='question'], [data-automation-id*='prompt']"
  },
  fileUpload: { selector: "input[type='file']", multiple: true },
  multiStep: {
    nextButton: "button[data-automation-id='nextButton'], button[data-automation-id='continueButton']",
    stepIndicator: "[data-automation-id='stepIndicator']",
    isLastStep: () => {
      const nextBtn = document.querySelector("button[data-automation-id='nextButton'], button[data-automation-id='continueButton']");
      return !nextBtn || nextBtn.hasAttribute("disabled");
    }
  },
  iframe: "iframe[src*='myworkdayjobs.com'], iframe[src*='workday.com']"
};

interface FillResult { filled: any[]; skipped: any[]; confidence: number; }

let fillBanner: HTMLElement | null = null;
let profile: any = null;
let currentIframe: HTMLIFrameElement | null = null;

function init(): void {
  console.log("[Career Copilot] Workday content script loaded");
  
  currentIframe = findIframe();
  if (currentIframe) {
    console.log("[Career Copilot] Found Workday iframe");
    currentIframe.addEventListener("load", () => injectIntoIframe());
    if (currentIframe.contentDocument?.readyState === "complete") {
      injectIntoIframe();
    }
  } else if (isApplicationPage()) {
    initMain();
  }
}

function findIframe(): HTMLIFrameElement | null {
  const iframes = document.querySelectorAll("iframe");
  for (const iframe of iframes) {
    const src = iframe.src || "";
    if (src.includes("myworkdayjobs.com") || src.includes("workday.com")) {
      return iframe as HTMLIFrameElement;
    }
  }
  return null;
}

async function injectIntoIframe(): Promise<void> {
  if (!currentIframe?.contentDocument) return;
  
  const iframeDoc = currentIframe.contentDocument;
  if (iframeDoc.getElementById("cc-fill-banner")) return;
  
  const script = iframeDoc.createElement("script");
  script.type = "module";
  script.src = chrome.runtime.getURL("content/workday-iframe.js");
  iframeDoc.head.appendChild(script);
}

async function initMain(): Promise<void> {
  console.log("[Career Copilot] Workday main content script loaded");
  await waitForForm();
  
  profile = await loadProfile();
  if (!profile) return;
  
  createFillBanner();
  chrome.runtime.onMessage.addListener(handleMessage);
}

function isApplicationPage(): boolean {
  return document.querySelector("[data-automation-id='applyFlow']") !== null ||
         document.querySelector("form[data-automation-id='applyForm']") !== null ||
         document.querySelector("iframe[src*='myworkdayjobs.com']") !== null ||
         document.querySelector("iframe[src*='workday.com']") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise(resolve => {
    const check = () => {
      if (document.querySelector("[data-automation-id='applyFlow'], form[data-automation-id='applyForm']") || findIframe()) {
        resolve();
      } else {
        setTimeout(check, 500);
      }
    };
    check();
  }
}

function findIframe(): HTMLIFrameElement | null {
  const iframes = document.querySelectorAll("iframe");
  for (const iframe of iframes) {
    const src = iframe.src || "";
    if (src.includes("myworkdayjobs.com") || src.includes("workday.com")) {
      return iframe as HTMLIFrameElement;
    }
  }
  return null;
}

function createFillBanner(): void {
  if (fillBanner) return;
  fillBanner = document.createElement("div");
  fillBanner.id = "cc-fill-banner";
  fillBanner.innerHTML = `
    <div class="cc-banner-content">
      <span class="cc-logo">🤖 Career Copilot (Workday)</span>
      <span class="cc-status">Ready to fill</span>
      <button id="cc-fill-btn" class="cc-btn cc-btn-primary">Fill Current Step</button>
      <button id="cc-next-btn" class="cc-btn cc-btn-secondary" style="display:none">Next Step →</button>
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
  document.body.prepend(fillBanner);
  fillBanner.querySelector("#cc-fill-btn")?.addEventListener("click", handleFill);
  fillBanner.querySelector("#cc-close-btn")?.addEventListener("click", () => fillBanner?.remove());
}

async function handleFill(): Promise<void> {
  const btn = fillBanner?.querySelector("#cc-fill-btn") as HTMLButtonElement;
  if (!btn) return;
  btn.disabled = true; btn.textContent = "Filling...";
  updateStatus("Filling current step...");
  try {
    const result = await fillForm();
    updateBanner(result);
    updateStatus(`Filled: ${result.filled.length}, Skipped: ${result.skipped.length}`);
    if (isLastStep()) {
      // Last step
    } else {
      const nextBtn = fillBanner?.querySelector("#cc-next-btn") as HTMLButtonElement;
      if (nextBtn) nextBtn.style.display = "inline-block";
    }
  } catch (error) {
    updateStatus("Error filling form");
    alert("Error filling form: " + (error as Error).message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "Fill Current Step"; }
  }
}

async function fillForm(): Promise<any> {
  const loadedProfile = await loadProfile();
  if (!loadedProfile) throw new Error("No profile loaded");
  
  const doc = currentIframe?.contentDocument || document;
  const config = getConfigForDocument(doc);
  
  const { mappings, skipped } = await mapFields(WORKDAY_CONFIG, loadedProfile);
  const filled: any[] = [];
  for (const [key, mapping] of Array.from(mappings.entries())) {
    try {
      await fillField(mapping.field, mapping.value, mapping.type);
      filled.push({ key, label: mapping.label, value: mapping.value });
    } catch (error) {
      console.error(`Failed to fill ${mapping.label}:`, error);
    }
  }
  return { filled, skipped, confidence: filled.length / (filled.length + skipped.length) };
}

function getConfigForDocument(doc: Document): any {
  return WORKDAY_CONFIG;
}

function fillField(element: HTMLElement, value: string | File, type: string): Promise<void> {
  return new Promise((resolve, reject) => {
    try {
      if (type === "file") { resolve(); return; }
      if (element instanceof HTMLSelectElement) {
        const option = Array.from(element.options).find(opt => opt.value.toLowerCase() === String(value).toLowerCase() || opt.text.toLowerCase().includes(String(value).toLowerCase()));
        if (option) element.value = option.value;
        else { const opt = Array.from(element.options).find(opt => opt.text.toLowerCase().includes(String(value).toLowerCase())); if (opt) element.value = opt.value; }
      } else if (element instanceof HTMLTextAreaElement) { element.value = String(value); }
      else if (element instanceof HTMLInputElement) { element.value = String(value); }
      else { element.textContent = String(value); }
      element.dispatchEvent(new Event("input", { bubbles: true }));
      element.dispatchEvent(new Event("change", { bubbles: true }));
      element.dispatchEvent(new Event("blur", { bubbles: true }));
      resolve();
    } catch (error) { reject(error); }
  }
}

function updateBanner(result: any) { }
function updateStatus(message: string) { const statusEl = fillBanner?.querySelector(".cc-status"); if (statusEl) statusEl.textContent = message; }
function isLastStep(): boolean { return false; }

function findIframe(): HTMLIFrameElement | null {
  const iframes = document.querySelectorAll("iframe");
  for (const iframe of iframes) {
    const src = iframe.src || "";
    if (src.includes("myworkdayjobs.com") || src.includes("workday.com")) {
      return iframe as HTMLIFrameElement;
    }
  }
  return null;
}

async function loadProfile(): Promise<any> {
  return new Promise(resolve => chrome.runtime.sendMessage({ type: "GET_PROFILE" }, (r) => resolve(r?.profile || null)));
}

function handleMessage(request: any, sender: any, sendResponse: any): boolean {
  switch (request.type) {
    case "FILL":
      fillForm().then(r => { sendResponse({ success: true, result: r }); }).catch(e => sendResponse({ success: false, error: e.message })); break;
    case "GET_STATUS": sendResponse({ hasProfile: true }); break;
  }
  return true;
}

function isApplicationPage(): boolean {
  return document.querySelector("[data-automation-id='applyFlow']") !== null ||
         document.querySelector("form[data-automation-id='applyForm']") !== null ||
         document.querySelector("iframe[src*='myworkdayjobs.com']") !== null ||
         document.querySelector("iframe[src*='workday.com']") !== null;
}

function waitForForm(): Promise<void> {
  return new Promise(resolve => {
    const check = () => {
      if (document.querySelector("[data-automation-id='applyFlow'], form[data-automation-id='applyForm']") || findIframe()) {
        resolve();
      } else {
        setTimeout(check, 500);
      }
    };
    check();
  }
}

function findIframe(): HTMLIFrameElement | null {
  const iframes = document.querySelectorAll("iframe");
  for (const iframe of iframes) {
    const src = iframe.src || "";
    if (src.includes("myworkdayjobs.com") || src.includes("workday.com")) {
      return iframe as HTMLIFrameElement;
    }
  }
  return null;
}

if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", () => init()); } else { init(); }