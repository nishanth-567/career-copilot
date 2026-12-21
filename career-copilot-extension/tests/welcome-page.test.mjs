import assert from "node:assert/strict";
import test from "node:test";
import { readdir, readFile } from "node:fs/promises";

const dist = new URL("../dist/", import.meta.url);

async function findHtmlFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const nested = await Promise.all(entries.map(async (entry) => {
    const path = new URL(`${entry.name}${entry.isDirectory() ? "/" : ""}`, directory);
    if (entry.isDirectory()) return findHtmlFiles(path);
    return entry.name.endsWith(".html") ? [path] : [];
  }));
  return nested.flat();
}

test("welcome page uses an external script and its Settings target is declared", async () => {
  const [html, script, manifestText] = await Promise.all([
    readFile(new URL("popup/welcome.html", dist), "utf8"),
    readFile(new URL("popup/welcome.js", dist), "utf8"),
    readFile(new URL("manifest.json", dist), "utf8"),
  ]);
  const manifest = JSON.parse(manifestText);

  assert.match(html, /<script type="module" src="welcome\.js"><\/script>/);
  assert.match(html, /fill ordinary application fields but never interacts with the challenge/);
  assert.match(html, /Complete it yourself, then review and submit manually/);
  assert.doesNotMatch(html, /<script>([\s\S]*?)<\/script>/);
  assert.match(script, /getStartedBtn[\s\S]*chrome\.runtime\.openOptionsPage\(\)/);
  assert.match(script, /skipBtn[\s\S]*window\.close\(\)/);
  assert.deepEqual(manifest.options_ui, {
    page: "popup/options.html",
    open_in_tab: true,
  });
});

test("all built extension HTML avoids inline scripts and event handlers", async () => {
  const htmlFiles = await findHtmlFiles(dist);
  assert.ok(htmlFiles.length > 0, "expected packaged extension HTML");

  for (const file of htmlFiles) {
    const html = await readFile(file, "utf8");
    const relativePath = new URL(file).pathname;
    assert.doesNotMatch(html, /\bon[a-z]+\s*=/i, `${relativePath} has an inline event handler`);
    assert.doesNotMatch(html, /<script\b(?![^>]*\bsrc\s*=)[^>]*>/i, `${relativePath} has an inline script`);
  }
});

test("toolbar action opens the popup while side panel remains explicitly available", async () => {
  const [manifestText, serviceWorker, popupHtml, sidePanelHtml, sidePanelScript] = await Promise.all([
    readFile(new URL("manifest.json", dist), "utf8"),
    readFile(new URL("background/service-worker.js", dist), "utf8"),
    readFile(new URL("popup/popup.html", dist), "utf8"),
    readFile(new URL("popup/sidepanel.html", dist), "utf8"),
    readFile(new URL("popup/sidepanel.js", dist), "utf8"),
  ]);
  const manifest = JSON.parse(manifestText);

  assert.equal(manifest.action.default_popup, "popup/popup.html");
  assert.equal(manifest.side_panel.default_path, "popup/sidepanel.html");
  assert.doesNotMatch(serviceWorker, /openPanelOnActionClick/);
  assert.match(popupHtml, /id="openSidePanelBtn"/);
  assert.match(sidePanelHtml, /id="noProfileSection"/);
  assert.match(sidePanelHtml, /id="openSettingsBtn"/);
  assert.match(sidePanelScript, /openSettingsBtn[\s\S]*openSettings\(\)/);
});

test("supported ATS loads challenge classification before the content entry", async () => {
  const manifest = JSON.parse(await readFile(new URL("manifest.json", dist), "utf8"));
  for (const scriptSet of manifest.content_scripts) {
    assert.deepEqual(scriptSet.js, ["shared/challenge-detection.js", "content/entry.js"]);
  }
});
