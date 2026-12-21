import assert from "node:assert/strict";
import test from "node:test";
import { webcrypto } from "node:crypto";
import { loadProfile } from "../dist/shared/storage.js";
import { encryptProfile } from "../dist/shared/crypto.js";

if (!globalThis.crypto) globalThis.crypto = webcrypto;

test("migrates the former co-located-key profile after a successful local unlock", async () => {
  const items = new Map();
  globalThis.chrome = {
    storage: {
      local: {
        async get(keys) {
          const result = {};
          for (const key of Array.isArray(keys) ? keys : [keys]) {
            if (items.has(key)) result[key] = items.get(key);
          }
          return result;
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

  const rawKey = crypto.getRandomValues(new Uint8Array(32));
  const key = await crypto.subtle.importKey("raw", rawKey, { name: "AES-GCM" }, false, ["encrypt"]);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const oldProfile = {
    profile: {
      personal: { fullName: "Synthetic User", email: "sample@example.test" },
      experience: [],
      education: [],
      projects: [],
      skills: { technical: [], tools: [], languages: [] },
      targetRoles: [],
      canonicalAnswers: {},
    },
  };
  const ciphertext = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    key,
    new TextEncoder().encode(JSON.stringify(oldProfile)),
  );
  items.set("career_copilot_profile", { data: Array.from(new Uint8Array(ciphertext)), iv: Array.from(iv) });
  items.set("career_copilot_key", Array.from(rawKey));

  const profile = await loadProfile("synthetic-new-passphrase");
  assert.equal(profile.personal.fullName, "Synthetic User");
  assert.equal(items.has("career_copilot_key"), false);
  assert.equal(items.get("career_copilot_profile").version, 2);
  assert.equal(items.get("career_copilot_profile").salt.length, 16);
});

test("an incorrect passphrase does not mutate encrypted storage", async () => {
  const items = new Map();
  globalThis.chrome = {
    storage: {
      local: {
        async get(keys) {
          const result = {};
          for (const key of Array.isArray(keys) ? keys : [keys]) {
            if (items.has(key)) result[key] = items.get(key);
          }
          return result;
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
  const encrypted = await encryptProfile(JSON.stringify({ personal: { fullName: "Synthetic User" } }), "synthetic-good-passphrase");
  items.set("career_copilot_profile", encrypted);
  const before = structuredClone([...items.entries()]);

  await assert.rejects(() => loadProfile("synthetic-wrong-passphrase"), /could not be unlocked/);
  assert.deepEqual([...items.entries()], before);
});
