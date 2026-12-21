import assert from "node:assert/strict";
import test from "node:test";
import { DEFAULT_PROFILE } from "../dist/shared/profile.js";

test("worker caches unlocked profiles in session storage, serves fills after wake, and locks cleanly", async () => {
  const sessionItems = new Map();
  const localItems = new Map([["career_copilot_profile", { version: 2, salt: [1], iv: [2], ciphertext: [3] }]]);
  const accessLevels = [];
  let messageListener;
  const runtimeId = "synthetic-extension";
  globalThis.chrome = {
    runtime: {
      id: runtimeId,
      getURL(path = "") {
        return `chrome-extension://${runtimeId}/${path}`;
      },
      onInstalled: { addListener() {} },
      onMessage: {
        addListener(listener) {
          messageListener = listener;
        },
      },
    },
    tabs: {
      onUpdated: { addListener() {} },
      query(_query, callback) {
        callback([]);
      },
      sendMessage() {},
    },
    contextMenus: {
      create() {},
      onClicked: { addListener() {} },
    },
    storage: {
      local: {
        async get(key) {
          return { [key]: localItems.get(key) };
        },
        async set(items) {
          for (const [key, value] of Object.entries(items)) localItems.set(key, value);
        },
        async remove(key) {
          localItems.delete(key);
        },
      },
      session: {
        async setAccessLevel(options) {
          accessLevels.push(options);
        },
        async get(key) {
          return { [key]: sessionItems.get(key) };
        },
        async set(items) {
          for (const [key, value] of Object.entries(items)) sessionItems.set(key, value);
        },
        async remove(keys) {
          for (const key of Array.isArray(keys) ? keys : [keys]) sessionItems.delete(key);
        },
      },
    },
  };

  await import("../dist/background/service-worker.js");
  assert.equal(typeof messageListener, "function");
  const send = (request, sender) => new Promise((resolve) => {
    const keepsChannelOpen = messageListener(request, sender, resolve);
    if (!keepsChannelOpen) resolve(undefined);
  });
  const optionsSender = { id: runtimeId, url: `chrome-extension://${runtimeId}/popup/options.html` };
  const profile = structuredClone(DEFAULT_PROFILE);
  profile.personal.fullName = "Synthetic Session Profile";
  profile.personal.email = "private@example.test";
  const resume = {
    name: "synthetic-resume.pdf",
    type: "application/pdf",
    size: 12,
    contentBase64: "c2Vuc2l0aXZlLWZpbGU=",
  };

  assert.deepEqual(await send({ type: "CACHE_PROFILE", profile, resume }, optionsSender), { success: true });
  assert.deepEqual(accessLevels, [{ accessLevel: "TRUSTED_CONTEXTS" }]);
  assert.equal(sessionItems.size, 2);
  assert.equal(localItems.has("career_copilot_profile"), true);
  assert.equal(JSON.stringify([...localItems.entries()]).includes("Synthetic Session Profile"), false);
  assert.equal(JSON.stringify([...localItems.entries()]).includes("private@example.test"), false);

  // The next request reads storage.session instead of relying on a worker global.
  assert.deepEqual(await send({ type: "GET_PROFILE" }, optionsSender), { profile });
  const fillResponse = await send({
    type: "GET_FILL_VALUES",
    fields: [{ id: "email", kind: "text", label: "email", question: "Email" }],
  }, {
    id: runtimeId,
    tab: { id: 8 },
    url: "https://boards.greenhouse.io/example/application",
  });
  assert.deepEqual(fillResponse, { success: true, values: { email: "private@example.test" } });

  const pageProfileResponse = await send({
    type: "GET_PROFILE",
  }, {
    id: runtimeId,
    tab: { id: 8 },
    url: "https://boards.greenhouse.io/example/application",
  });
  assert.equal(pageProfileResponse.profile, undefined);
  assert.match(pageProfileResponse.error, /restricted to extension pages/);

  assert.deepEqual(await send({ type: "GET_STATUS" }, optionsSender), {
    hasProfile: true,
    hasResume: true,
    locked: false,
  });
  assert.deepEqual(await send({
    type: "GET_RESUME_FOR_ATTACH",
  }, {
    id: runtimeId,
    tab: { id: 8 },
    url: "https://jobs.lever.co/example/123",
  }), { success: true, resume });
  assert.deepEqual(await send({
    type: "GET_RESUME_FOR_ATTACH",
  }, {
    id: runtimeId,
    tab: { id: 8 },
    url: "https://example.test/application",
  }), { success: false, error: "Saved resumes are available only on supported application pages." });

  assert.deepEqual(await send({ type: "LOCK_PROFILE" }, optionsSender), { success: true });
  assert.deepEqual(await send({ type: "GET_PROFILE" }, optionsSender), {
    locked: true,
    error: "Profile locked. Unlock it in Settings.",
  });
  assert.equal(sessionItems.size, 0);
  assert.equal(localItems.has("career_copilot_profile"), true);
});
