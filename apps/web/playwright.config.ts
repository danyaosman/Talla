import {defineConfig} from "@playwright/test";
const lab = process.env.TALLA_LAB === "1";
const isolated = process.env.STUDIO_TEST === "1" && process.env.MODEL_MODE === "mock";
const webPort = isolated ? 3012 : lab ? 3011 : 3000;
const apiPort = isolated ? 8012 : lab ? 8011 : 8000;
const webUrl = `http://127.0.0.1:${webPort}`;
export default defineConfig({
  testMatch: process.env.MODEL_MODE==="real" ? "**/gemini.spec.ts" : "**/*.spec.ts",
  testDir: "./e2e", workers: 1, timeout: 60000,
  use: {baseURL:webUrl,channel:"chrome"},
  webServer: [
    {command:"npm run emulator",port:9099,reuseExistingServer:lab||isolated,timeout:120000},
    {command:"..\\..\\.venv\\Scripts\\python.exe -m uvicorn talla.main:app --app-dir ../api --host 127.0.0.1 --ws-max-size 524289"+` --port ${apiPort}`,url:`http://127.0.0.1:${apiPort}/health`},
    {command:`npm run dev -- --port ${webPort}`,env:{NEXT_PUBLIC_LAB:lab?"1":"0",NEXT_PUBLIC_STUDIO_TEST:isolated?"1":"0"},url:webUrl,timeout:120000}
  ]
});
