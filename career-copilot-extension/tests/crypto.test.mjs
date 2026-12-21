import assert from "node:assert/strict";
import test from "node:test";
import { webcrypto } from "node:crypto";
import { decryptProfile, encryptProfile } from "../dist/shared/crypto.js";

if (!globalThis.crypto) globalThis.crypto = webcrypto;

test("encrypts and decrypts with a passphrase without storing plaintext or key material", async () => {
  const plaintext = JSON.stringify({ personal: { email: "sample@example.test" } });
  const record = await encryptProfile(plaintext, "synthetic-passphrase-12");

  assert.deepEqual(Object.keys(record).sort(), ["ciphertext", "iv", "salt", "version"]);
  assert.equal(record.version, 2);
  assert.notDeepEqual(record.ciphertext, Array.from(new TextEncoder().encode(plaintext)));
  assert.equal(await decryptProfile(record, "synthetic-passphrase-12"), plaintext);
});

test("rejects an incorrect passphrase", async () => {
  const record = await encryptProfile("synthetic profile", "synthetic-passphrase-12");
  await assert.rejects(() => decryptProfile(record, "incorrect-passphrase"));
});
