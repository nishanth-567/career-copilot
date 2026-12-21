const PBKDF2_ITERATIONS = 600_000;
const KEY_LENGTH = 256;

export interface EncryptedProfile {
  version: 2;
  salt: number[];
  iv: number[];
  ciphertext: number[];
}

export interface EncryptedBytes {
  salt: number[];
  iv: number[];
  ciphertext: string;
}

function bytesToArray(bytes: Uint8Array): number[] {
  return Array.from(bytes);
}

function arrayToBytes(values: number[]): Uint8Array {
  return new Uint8Array(values);
}

function bufferSource(bytes: Uint8Array): ArrayBuffer {
  const buffer = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(buffer).set(bytes);
  return buffer;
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

async function deriveKey(passphrase: string, salt: Uint8Array): Promise<CryptoKey> {
  const material = await crypto.subtle.importKey(
    "raw",
    bufferSource(new TextEncoder().encode(passphrase)),
    "PBKDF2",
    false,
    ["deriveKey"],
  );

  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt: bufferSource(salt), iterations: PBKDF2_ITERATIONS, hash: "SHA-256" },
    material,
    { name: "AES-GCM", length: KEY_LENGTH },
    false,
    ["encrypt", "decrypt"],
  );
}

export async function encryptProfile(plaintext: string, passphrase: string): Promise<EncryptedProfile> {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await deriveKey(passphrase, salt);
  const ciphertext = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv: bufferSource(iv) },
    key,
    bufferSource(new TextEncoder().encode(plaintext)),
  );

  return {
    version: 2,
    salt: bytesToArray(salt),
    iv: bytesToArray(iv),
    ciphertext: bytesToArray(new Uint8Array(ciphertext)),
  };
}

export async function decryptProfile(record: EncryptedProfile, passphrase: string): Promise<string> {
  const key = await deriveKey(passphrase, arrayToBytes(record.salt));
  const plaintext = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: bufferSource(arrayToBytes(record.iv)) },
    key,
    bufferSource(arrayToBytes(record.ciphertext)),
  );

  return new TextDecoder().decode(plaintext);
}

export async function encryptBytes(plaintext: Uint8Array, passphrase: string): Promise<EncryptedBytes> {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await deriveKey(passphrase, salt);
  const ciphertext = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv: bufferSource(iv) },
    key,
    bufferSource(plaintext),
  );

  return {
    salt: bytesToArray(salt),
    iv: bytesToArray(iv),
    ciphertext: bytesToBase64(new Uint8Array(ciphertext)),
  };
}

export async function decryptBytes(record: EncryptedBytes, passphrase: string): Promise<Uint8Array> {
  const plaintext = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: bufferSource(arrayToBytes(record.iv)) },
    await deriveKey(passphrase, arrayToBytes(record.salt)),
    bufferSource(base64ToBytes(record.ciphertext)),
  );
  return new Uint8Array(plaintext);
}
