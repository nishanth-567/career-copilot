// Background service worker for Career Copilot extension
import { Profile } from "../shared/profile.js";
import { FillField, resolveFillValues } from "../shared/fill-values.js";
import {
  clearUnlockedProfile,
  getUnlockedProfile,
  getUnlockedResume,
  storeUnlockedProfile,
  storeUnlockedResume,
} from "../shared/session-profile.js";
import { MAX_RESUME_BYTES, UnlockedResume } from "../shared/resume-storage.js";

console.log("[Career Copilot] Background service worker started");

function isOptionsPage(sender: chrome.runtime.MessageSender): boolean {
  const optionsUrl = chrome.runtime.getURL("popup/options.html");
  return sender.id === chrome.runtime.id && !!sender.url && sender.url.startsWith(optionsUrl);
}

function isExtensionPage(sender: chrome.runtime.MessageSender): boolean {
  return sender.id === chrome.runtime.id
    && !!sender.url
    && sender.url.startsWith(chrome.runtime.getURL(""));
}

function isSupportedContentPage(sender: chrome.runtime.MessageSender): boolean {
  return sender.id === chrome.runtime.id
    && !!sender.tab?.id
    && !!sender.url
    && detectPlatform(sender.url) !== "unknown";
}

function isFillField(value: unknown): value is FillField {
  if (!value || typeof value !== "object") return false;
  const field = value as Record<string, unknown>;
  return typeof field.id === "string" && field.id.length <= 64
    && ["text", "select", "radio", "checkbox"].includes(String(field.kind))
    && typeof field.label === "string" && field.label.length <= 1000
    && typeof field.question === "string" && field.question.length <= 2000
    && (field.options === undefined || (
      Array.isArray(field.options)
      && field.options.length <= 100
      && field.options.every((option) => typeof option === "string" && option.length <= 1000)
    ));
}

function isUnlockedResume(value: unknown): value is UnlockedResume {
  if (!value || typeof value !== "object") return false;
  const resume = value as Record<string, unknown>;
  return typeof resume.name === "string" && resume.name.length > 0 && resume.name.length <= 255
    && typeof resume.type === "string" && resume.type.length <= 128
    && typeof resume.size === "number" && Number.isInteger(resume.size)
    && resume.size > 0 && resume.size <= MAX_RESUME_BYTES
    && typeof resume.contentBase64 === "string"
    && resume.contentBase64.length <= Math.ceil(MAX_RESUME_BYTES * 4 / 3) + 8;
}

chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === "install") {
    chrome.tabs.create({ url: chrome.runtime.getURL("popup/welcome.html") });
  }
});

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  switch (request.type) {
    case "GET_PROFILE":
      if (!isExtensionPage(sender)) {
        sendResponse({ error: "Profile access is restricted to extension pages." });
        return false;
      }
      getUnlockedProfile()
        .then((profile) => sendResponse(profile
          ? { profile }
          : { locked: true, error: "Profile locked. Unlock it in Settings." }))
        .catch((error: Error) => sendResponse({ error: `Could not read the unlocked profile: ${error.message}` }));
      return true;

    case "GET_FILL_VALUES":
      if (!isSupportedContentPage(sender)) {
        sendResponse({ success: false, error: "Fill values are available only on supported application pages." });
        return false;
      }
      if (!Array.isArray(request.fields) || request.fields.length > 200 || !request.fields.every(isFillField)) {
        sendResponse({ success: false, error: "Invalid visible-field request." });
        return false;
      }
      getUnlockedProfile()
        .then((profile) => {
          if (!profile) {
            sendResponse({ success: false, error: "Profile locked. Unlock it in Settings." });
            return;
          }
          sendResponse({
            success: true,
            values: resolveFillValues(profile, request.fields as FillField[]),
          });
        })
        .catch((error: Error) => sendResponse({ success: false, error: `Could not read the unlocked profile: ${error.message}` }));
      return true;

    case "CACHE_PROFILE":
      if (!isOptionsPage(sender)) {
        sendResponse({ success: false, error: "Only the Settings page can unlock a profile." });
        return false;
      }
      if (request.resume !== null && request.resume !== undefined && !isUnlockedResume(request.resume)) {
        sendResponse({ success: false, error: "Invalid unlocked resume data." });
        return false;
      }
      storeUnlockedProfile(request.profile as Profile)
        .then(() => storeUnlockedResume(isUnlockedResume(request.resume) ? request.resume : null))
        .then(() => {
          sendResponse({ success: true });
          const hasResume = isUnlockedResume(request.resume);
          chrome.tabs.query({ currentWindow: true }, (tabs) => {
            tabs.filter((tab) => tab.id && tab.url && detectPlatform(tab.url) !== "unknown")
              .forEach((tab) => {
                chrome.tabs.sendMessage(tab.id!, { type: "PROFILE_UNLOCKED", hasResume }, () => {
                  void chrome.runtime.lastError;
                });
              });
          });
        })
        .catch((error: Error) => sendResponse({ success: false, error: `Could not cache the unlocked profile for this session: ${error.message}` }));
      return true;

    case "GET_RESUME_FOR_ATTACH":
      if (!isSupportedContentPage(sender)) {
        sendResponse({ success: false, error: "Saved resumes are available only on supported application pages." });
        return false;
      }
      Promise.all([getUnlockedProfile(), getUnlockedResume()])
        .then(([profile, resume]) => {
          if (!profile) {
            sendResponse({ success: false, error: "Profile locked. Unlock it in Settings before attaching a saved resume." });
            return;
          }
          if (!resume) {
            sendResponse({ success: false, error: "No saved resume is unlocked. Add one in Settings or use the site's upload control." });
            return;
          }
          sendResponse({ success: true, resume });
        })
        .catch((error: Error) => sendResponse({ success: false, error: `Could not read the unlocked resume: ${error.message}` }));
      return true;

    case "LOCK_PROFILE":
      if (!isOptionsPage(sender)) {
        sendResponse({ success: false, error: "Only the Settings page can lock a profile." });
        return false;
      }
      clearUnlockedProfile()
        .then(() => sendResponse({ success: true }))
        .catch((error: Error) => sendResponse({ success: false, error: `Could not lock the profile: ${error.message}` }));
      return true;

    case "GET_STATUS":
      if (!isExtensionPage(sender) && !isSupportedContentPage(sender)) {
        sendResponse({ hasProfile: false, locked: true });
        return false;
      }
      getUnlockedProfile()
        .then(async (profile) => {
          const resume = profile ? await getUnlockedResume() : null;
          sendResponse({ hasProfile: profile !== null, hasResume: resume !== null, locked: profile === null });
        })
        .catch((error: Error) => sendResponse({ error: `Could not read profile status: ${error.message}` }));
      return true;

    case "FILL_FORM":
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (tabs[0]?.id) {
          chrome.tabs.sendMessage(tabs[0].id, { type: "FILL" }, (response) => {
            sendResponse(response || { success: false, error: "No content script is available on this page." });
          });
        } else {
          sendResponse({ success: false, error: "No active tab." });
        }
      });
      return true;

    case "DETECT_PLATFORM": {
      const url = request.url || sender.tab?.url || "";
      sendResponse({ platform: detectPlatform(url) });
      return false;
    }

    case "GET_JOB_DATA":
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (tabs[0]?.id) {
          chrome.tabs.sendMessage(tabs[0].id, { type: "EXTRACT_JOB_DATA" }, (response) => {
            sendResponse(response || { success: false, error: "No content script is available on this page." });
          });
        } else {
          sendResponse({ success: false, error: "No active tab." });
        }
      });
      return true;
  }

  return false;
});

function detectPlatform(url: string): string {
  try {
    const hostname = new URL(url).hostname.toLowerCase();
    if (hostname === "boards.greenhouse.io" || hostname === "job-boards.greenhouse.io") return "greenhouse";
    if (hostname === "jobs.lever.co") return "lever";
    if (hostname === "jobs.ashbyhq.com") return "ashby";
    return "unknown";
  } catch {
    return "unknown";
  }
}

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === "complete" && tab.url) {
    const platform = detectPlatform(tab.url);
    if (platform !== "unknown") {
      console.log(`[Career Copilot] Detected ${platform} on ${tab.url}`);
    }
  }
});

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "fill-application",
    title: "Fill with Career Copilot",
    contexts: ["page"],
    documentUrlPatterns: [
      "https://boards.greenhouse.io/*",
      "https://job-boards.greenhouse.io/*",
      "https://jobs.lever.co/*",
      "https://jobs.ashbyhq.com/*",
    ],
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === "fill-application" && tab?.id) {
    chrome.tabs.sendMessage(tab.id, { type: "FILL" });
  }
});

export { detectPlatform };
