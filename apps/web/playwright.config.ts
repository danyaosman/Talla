import {defineConfig} from "@playwright/test";
export default defineConfig({
  testDir: "./e2e", workers: 1, timeout: 60000,
  use: {baseURL:"http://127.0.0.1:3000",channel:"chrome"},
  webServer: [
    {command:"npm run emulator",port:9099,timeout:120000},
    {command:"..\\..\\.venv\\Scripts\\python.exe -m uvicorn talla.main:app --app-dir ../api --host 127.0.0.1 --ws-max-size 524289",url:"http://127.0.0.1:8000/health"},
    {command:"npm run dev",url:"http://127.0.0.1:3000",timeout:120000}
  ]
});
