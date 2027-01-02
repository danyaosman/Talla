import {defineConfig} from "@playwright/test";

// Dedicated local Studio with emulated Auth. The spec fulfills all Studio API routes.
export default defineConfig({
  testDir:"./e2e", testMatch:"**/onboarding.spec.ts", workers:1, timeout:45000,
  use:{baseURL:"http://127.0.0.1:3027",channel:"chrome"},
  webServer:[
    {command:"npm run emulator", port:9099, reuseExistingServer:true, timeout:120000},
    {command:"npm run dev -- --port 3027", url:"http://127.0.0.1:3027", reuseExistingServer:true,
      env:{NEXT_PUBLIC_TALLA_AUTH_MODE:"emulator",NEXT_PUBLIC_TALLA_ACCESS_MODE:"authenticated"},timeout:120000}
  ]
});
