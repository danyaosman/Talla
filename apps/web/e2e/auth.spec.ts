import {test,expect} from "@playwright/test";

test("private entry, persistence and sign-out", async ({page}) => {
  await page.goto("/profile");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByRole("button",{name:"Sign in"})).toBeVisible();
  await expect(page.getByText(/register|sign up|continue as guest/i)).toHaveCount(0);
  const email=process.env.TALLA_EMULATOR_EMAIL;
  const password=process.env.TALLA_EMULATOR_PASSWORD;
  if(!email || !password)return;
  expect(new URL(page.url()).hostname).toBe("127.0.0.1");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("checkbox",{name:"I accept the privacy policy"}).check();
  await page.getByRole("button",{name:"Sign in"}).click();
  await expect(page.locator("main.studio")).toBeVisible();
  await page.goto("/sign-in");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.locator("main.studio")).toBeVisible();
  await expect(page.locator(".welcome")).toHaveCount(0);
  await page.getByRole("link",{name:"My Style & Profile"}).click();
  await expect(page).toHaveURL(/\/profile$/);
  await page.reload();
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByRole("link",{name:"Studio"})).toHaveCount(0);
});
