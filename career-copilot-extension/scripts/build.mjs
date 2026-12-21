import { cp, mkdir, copyFile } from "node:fs/promises";

await mkdir("dist/popup", { recursive: true });
await mkdir("dist/public", { recursive: true });
await mkdir("dist/vendor", { recursive: true });
await mkdir("dist/licenses", { recursive: true });
await copyFile("manifest.json", "dist/manifest.json");
await copyFile("node_modules/js-yaml/dist/js-yaml.mjs", "dist/vendor/js-yaml.mjs");
await copyFile("node_modules/js-yaml/LICENSE", "dist/licenses/js-yaml-LICENSE");
await cp("public", "dist/public", { recursive: true });
await cp("src/popup", "dist/popup", {
  recursive: true,
  filter: (source) => !source.includes(".") || source.endsWith(".html")
});
await import("./generate-icons.mjs");
