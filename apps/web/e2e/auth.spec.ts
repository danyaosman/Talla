import {test,expect} from "@playwright/test";

test("guest signs in, reaches both pages and signs out", async ({page}) => {
  await page.goto("/");
  await page.getByRole("button",{name:"Sign in as demo guest"}).click();
  await expect(page.getByText(/Mock provider/)).toBeVisible({timeout:15000});
  await page.getByRole("link",{name:"My Style & Profile"}).click();
  await expect(page.getByRole("heading",{name:"Privacy"})).toBeVisible();
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page.getByRole("link",{name:"Studio"})).toHaveCount(0);
});
