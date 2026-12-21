import assert from "node:assert/strict";
import test from "node:test";
import { webcrypto } from "node:crypto";
import {
  loadResume,
  MAX_RESUME_BYTES,
  removeResume,
  saveResume,
} from "../dist/shared/resume-storage.js";

if (!globalThis.crypto) globalThis.crypto = webcrypto;
if (!globalThis.btoa) {
  globalThis.btoa = (value) => Buffer.from(value, "binary").toString("base64");
}
if (!globalThis.atob) {
  globalThis.atob = (value) => Buffer.from(value, "base64").toString("binary");
}

function installStorage() {
  const items = new Map();
  globalThis.chrome = {
    storage: {
      local: {
        async get(key) {
          return { [key]: items.get(key) };
        },
        async set(values) {
          for (const [key, value] of Object.entries(values)) items.set(key, value);
        },
        async remove(keys) {
          for (const key of Array.isArray(keys) ? keys : [keys]) items.delete(key);
        },
      },
    },
  };
  return items;
}

function syntheticFile(name, bytes) {
  return {
    name,
    type: "application/pdf",
    size: bytes.length,
    async arrayBuffer() {
      return Uint8Array.from(bytes).buffer;
    },
  };
}

test("saves resume contents encrypted and unlocks only with the profile passphrase", async () => {
  const items = installStorage();
  const secretText = "synthetic-private-resume-marker";
  const original = new TextEncoder().encode(secretText);
  const metadata = await saveResume(
    syntheticFile("sample-resume.pdf", original),
    "synthetic-profile-passphrase",
  );
  const serializedRecord = JSON.stringify([...items.entries()]);

  assert.equal(serializedRecord.includes(secretText), false);
  assert.equal(metadata.name, "sample-resume.pdf");
  assert.equal(metadata.size, original.length);
  assert.equal(
    new TextDecoder().decode(Buffer.from(metadata.contentBase64, "base64")),
    secretText,
  );
  assert.deepEqual(await loadResume("synthetic-profile-passphrase"), metadata);
  await assert.rejects(() => loadResume("incorrect-profile-passphrase"), /could not be unlocked/);
});

test("rejects unsupported, empty, and oversized resume files", async () => {
  installStorage();
  await assert.rejects(
    () => saveResume(syntheticFile("resume.txt", [1]), "synthetic-profile-passphrase"),
    /PDF, DOC, or DOCX/,
  );
  await assert.rejects(
    () => saveResume(syntheticFile("empty.pdf", []), "synthetic-profile-passphrase"),
    /empty/,
  );
  await assert.rejects(
    () => saveResume(syntheticFile("large.pdf", new Uint8Array(MAX_RESUME_BYTES + 1)), "synthetic-profile-passphrase"),
    /4 MiB or smaller/,
  );
});

test("removes the encrypted resume from local extension storage", async () => {
  const items = installStorage();
  await saveResume(syntheticFile("sample-resume.pdf", [1, 2, 3]), "synthetic-profile-passphrase");
  assert.equal(items.size, 1);
  await removeResume();
  assert.equal(items.size, 0);
  assert.equal(await loadResume("synthetic-profile-passphrase"), null);
});

test("reports when the browser's local extension storage quota is exhausted", async () => {
  installStorage();
  chrome.storage.local.set = async () => {
    throw new Error("QUOTA_BYTES exceeded");
  };
  await assert.rejects(
    () => saveResume(syntheticFile("sample-resume.pdf", [1, 2, 3]), "synthetic-profile-passphrase"),
    /Not enough browser extension storage/,
  );
});
