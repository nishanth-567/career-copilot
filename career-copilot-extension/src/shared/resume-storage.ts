import { decryptBytes, encryptBytes, EncryptedBytes } from "./crypto.js";

export const MAX_RESUME_BYTES = 4 * 1024 * 1024;
const RESUME_STORAGE_KEY = "career_copilot_encrypted_resume";

export interface ResumeMetadata {
  name: string;
  type: string;
  size: number;
}

export interface UnlockedResume extends ResumeMetadata {
  contentBase64: string;
}

interface StoredResume extends EncryptedBytes, ResumeMetadata {
  version: 1;
}

function isStoredResume(value: unknown): value is StoredResume {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return record.version === 1
    && typeof record.name === "string"
    && typeof record.type === "string"
    && typeof record.size === "number"
    && Array.isArray(record.salt)
    && record.salt.every((item) => Number.isInteger(item) && item >= 0 && item <= 255)
    && Array.isArray(record.iv)
    && record.iv.every((item) => Number.isInteger(item) && item >= 0 && item <= 255)
    && typeof record.ciphertext === "string";
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  const chunkSize = 0x8000;
  for (let offset = 0; offset < bytes.length; offset += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + chunkSize));
  }
  return btoa(binary);
}

function base64ToBytes(value: string): Uint8Array {
  const binary = atob(value);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

function validateResume(file: File): void {
  const extension = file.name.toLowerCase().split(".").pop();
  if (!["pdf", "doc", "docx"].includes(extension || "")) {
    throw new Error("Choose a PDF, DOC, or DOCX resume.");
  }
  if (file.size === 0) throw new Error("The selected resume file is empty.");
  if (file.size > MAX_RESUME_BYTES) {
    throw new Error("Resume files must be 4 MiB or smaller to fit browser extension storage.");
  }
}

export async function saveResume(file: File, passphrase: string): Promise<UnlockedResume> {
  validateResume(file);
  const bytes = new Uint8Array(await file.arrayBuffer());
  const encrypted = await encryptBytes(bytes, passphrase);
  const record: StoredResume = {
    version: 1,
    name: file.name,
    type: file.type || "application/octet-stream",
    size: file.size,
    ...encrypted,
  };
  try {
    await chrome.storage.local.set({ [RESUME_STORAGE_KEY]: record });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    if (/quota|exceed|limit/i.test(message)) {
      throw new Error("Not enough browser extension storage for this resume. Remove other extension data or choose a smaller file.");
    }
    throw error;
  }
  return {
    name: record.name,
    type: record.type,
    size: record.size,
    contentBase64: bytesToBase64(bytes),
  };
}

export async function loadResume(passphrase: string): Promise<UnlockedResume | null> {
  const stored = await chrome.storage.local.get(RESUME_STORAGE_KEY);
  const value: unknown = stored[RESUME_STORAGE_KEY];
  if (value === undefined) return null;
  if (!isStoredResume(value)) throw new Error("The saved resume format is invalid. Remove it and choose the file again.");
  if (value.size > MAX_RESUME_BYTES) {
    throw new Error("The saved resume exceeds the 4 MiB extension storage limit.");
  }

  try {
    const bytes = await decryptBytes(value, passphrase);
    if (bytes.byteLength !== value.size) throw new Error("Resume size did not match its encrypted metadata.");
    return {
      name: value.name,
      type: value.type,
      size: value.size,
      contentBase64: bytesToBase64(bytes),
    };
  } catch {
    throw new Error("The saved resume could not be unlocked. Re-select it in Settings after unlocking the profile.");
  }
}

export async function removeResume(): Promise<void> {
  await chrome.storage.local.remove(RESUME_STORAGE_KEY);
}
