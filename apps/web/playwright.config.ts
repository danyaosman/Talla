import {defineConfig} from "@playwright/test";
const lab = process.env.TALLA_LAB === "1";
export default defineConfig({
  testMatch: process.env.MODEL_MODE==="real" ? "**/gemini.spec.ts" : "**/*.spec.ts",
  testDir: "./e2e", workers: 1, timeout: 60000,
  use: {baseURL:lab?"http://127.0.0.1:3011":"http://127.0.0.1:3000",channel:"chrome"},
  webServer: [
    {command:"npm run emulator",port:9099,reuseExistingServer:lab,timeout:120000},
    {command:"..\\..\\.venv\\Scripts\\python.exe -m uvicorn talla.main:app --app-dir ../api --host 127.0.0.1 --ws-max-size 524289"+(lab?" --port 8011":""),url:lab?"http://127.0.0.1:8011/health":"http://127.0.0.1:8000/health"},
    {command:lab?"npm run dev -- --port 3011":"npm run dev",env:{NEXT_PUBLIC_LAB:lab?"1":"0"},url:lab?"http://127.0.0.1:3011":"http://127.0.0.1:3000",timeout:120000}
  ]
});
