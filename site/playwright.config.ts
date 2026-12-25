import { defineConfig } from "@playwright/test";

/* Runs against the built page in out/, under the same address path as the live page. Build it first with npm run build. */
const base = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const url = `http://127.0.0.1:4173${base}/`;

export default defineConfig({
  testDir: "tests",
  timeout: 45_000,
  reporter: "list",
  use: { baseURL: url },
  webServer: {
    command: base ? `rm -rf .serve && mkdir .serve && ln -s ../out .serve${base} && python3 -m http.server 4173 --bind 127.0.0.1 -d .serve` : "python3 -m http.server 4173 --bind 127.0.0.1 -d out",
    url,
    reuseExistingServer: false,
    stdout: "ignore",
    stderr: "ignore",
  },
});
