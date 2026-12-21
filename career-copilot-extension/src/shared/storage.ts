import { decryptProfile, encryptProfile, EncryptedProfile } from "./crypto.js";
import {
  DEFAULT_PROFILE,
  PROFILE_STORAGE_KEY,
  PROFILE_VERSION,
  Profile,
} from "./profile.js";

const LEGACY_KEY_NAME = "career_copilot_key";

interface LegacyEncryptedProfile {
  data: number[];
  iv: number[];
}

function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function stringMap(value: unknown): Record<string, string> {
  if (!isObject(value)) return {};
  return Object.fromEntries(
    Object.entries(value).filter((entry): entry is [string, string] => typeof entry[1] === "string"),
  );
}

export function normalizeProfile(value: unknown): Profile {
  if (!isObject(value)) throw new Error("Imported profile must be an object.");
  const personal = isObject(value.personal) ? value.personal : {};
  const location = isObject(personal.location) ? personal.location : {};
  const links = isObject(personal.links) ? personal.links : {};
  const skills = isObject(value.skills) ? value.skills : {};
  const preferences = isObject(value.preferences) ? value.preferences : {};

  return {
    ...DEFAULT_PROFILE,
    ...value,
    personal: {
      ...DEFAULT_PROFILE.personal,
      ...personal,
      location: { ...DEFAULT_PROFILE.personal.location, ...location },
      links: { ...DEFAULT_PROFILE.personal.links, ...links },
    },
    experience: Array.isArray(value.experience) ? value.experience as Profile["experience"] : [],
    education: Array.isArray(value.education) ? value.education as Profile["education"] : [],
    projects: Array.isArray(value.projects) ? value.projects as Profile["projects"] : [],
    targetRoles: stringList(value.targetRoles),
    targetLocations: stringList(value.targetLocations),
    skills: {
      technical: stringList(skills.technical),
      tools: stringList(skills.tools),
      languages: stringList(skills.languages),
    },
    documents: { resume: null, coverLetter: null },
    preferences: { ...DEFAULT_PROFILE.preferences, ...preferences },
    canonicalAnswers: stringMap(value.canonicalAnswers),
  } as Profile;
}

function isEncryptedProfile(value: unknown): value is EncryptedProfile {
  return isObject(value)
    && value.version === 2
    && Array.isArray(value.salt)
    && Array.isArray(value.iv)
    && Array.isArray(value.ciphertext);
}

function isLegacyEncryptedProfile(value: unknown): value is LegacyEncryptedProfile {
  return isObject(value) && Array.isArray(value.data) && Array.isArray(value.iv);
}

async function decryptLegacyProfile(
  encrypted: LegacyEncryptedProfile,
  legacyKey: number[],
): Promise<Profile> {
  const key = await crypto.subtle.importKey(
    "raw",
    new Uint8Array(legacyKey),
    { name: "AES-GCM" },
    false,
    ["decrypt"],
  );
  const plaintext = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: new Uint8Array(encrypted.iv) },
    key,
    new Uint8Array(encrypted.data),
  );
  const oldStorage: unknown = JSON.parse(new TextDecoder().decode(plaintext));
  if (!isObject(oldStorage) || !isObject(oldStorage.profile)) {
    throw new Error("Legacy profile data is invalid.");
  }
  return normalizeProfile(oldStorage.profile);
}

export async function saveProfile(profile: Profile, passphrase: string): Promise<void> {
  if (passphrase.length < 12) {
    throw new Error("Passphrase must contain at least 12 characters.");
  }
  const encrypted = await encryptProfile(JSON.stringify(profile), passphrase);
  await chrome.storage.local.set({ [PROFILE_STORAGE_KEY]: encrypted });
  await chrome.storage.local.remove(LEGACY_KEY_NAME);
}

export async function loadProfile(passphrase: string): Promise<Profile | null> {
  const stored = await chrome.storage.local.get([PROFILE_STORAGE_KEY, LEGACY_KEY_NAME]);
  const value: unknown = stored[PROFILE_STORAGE_KEY];
  if (!value) return null;

  try {
    if (isEncryptedProfile(value)) {
      return normalizeProfile(JSON.parse(await decryptProfile(value, passphrase)));
    }

    if (isLegacyEncryptedProfile(value) && Array.isArray(stored[LEGACY_KEY_NAME])) {
      const profile = await decryptLegacyProfile(value, stored[LEGACY_KEY_NAME] as number[]);
      await saveProfile(profile, passphrase);
      return profile;
    }
  } catch {
    throw new Error("The saved profile could not be unlocked. Check the passphrase or import a new profile.");
  }

  throw new Error("The saved profile format is invalid. Import a new profile in Settings.");
}

export async function clearProfile(): Promise<void> {
  await chrome.storage.local.remove([PROFILE_STORAGE_KEY, LEGACY_KEY_NAME]);
}

export async function hasProfile(): Promise<boolean> {
  const stored = await chrome.storage.local.get(PROFILE_STORAGE_KEY);
  return !!stored[PROFILE_STORAGE_KEY];
}

export { PROFILE_VERSION };
