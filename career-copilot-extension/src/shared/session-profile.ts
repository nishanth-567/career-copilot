import { Profile } from "./profile.js";
import { UnlockedResume } from "./resume-storage.js";

const SESSION_PROFILE_KEY = "career_copilot_unlocked_profile";
const SESSION_RESUME_KEY = "career_copilot_unlocked_resume";
let sessionAccessReady: Promise<void> | null = null;

export function initializeProfileSession(): Promise<void> {
  if (!sessionAccessReady) {
    sessionAccessReady = chrome.storage.session.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" });
  }
  return sessionAccessReady;
}

export async function storeUnlockedProfile(profile: Profile): Promise<void> {
  await initializeProfileSession();
  await chrome.storage.session.set({ [SESSION_PROFILE_KEY]: profile });
}

export async function storeUnlockedResume(resume: UnlockedResume | null): Promise<void> {
  await initializeProfileSession();
  if (resume) await chrome.storage.session.set({ [SESSION_RESUME_KEY]: resume });
  else await chrome.storage.session.remove(SESSION_RESUME_KEY);
}

export async function getUnlockedResume(): Promise<UnlockedResume | null> {
  await initializeProfileSession();
  const stored = await chrome.storage.session.get(SESSION_RESUME_KEY);
  const resume: unknown = stored[SESSION_RESUME_KEY];
  return resume && typeof resume === "object" ? resume as UnlockedResume : null;
}

export async function getUnlockedProfile(): Promise<Profile | null> {
  await initializeProfileSession();
  const stored = await chrome.storage.session.get(SESSION_PROFILE_KEY);
  const profile: unknown = stored[SESSION_PROFILE_KEY];
  return profile && typeof profile === "object" ? profile as Profile : null;
}

export async function clearUnlockedProfile(): Promise<void> {
  await initializeProfileSession();
  await chrome.storage.session.remove([SESSION_PROFILE_KEY, SESSION_RESUME_KEY]);
}
