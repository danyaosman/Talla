import {test,expect} from "@playwright/test";

test("research snapshot, saved sizes and strict budget",async ({page})=>{
  await page.goto("/");
  await page.getByRole("button",{name:"Sign in as demo guest"}).click();
  await expect(page.getByText(/30 listings/)).toBeVisible({timeout:20000});
  await page.getByText("Browse the collection").click();
  await expect(page.locator("details article")).toHaveCount(30);
  await page.getByLabel("Search catalog").fill("TALLA-W-009");
  await expect(page.locator("details article")).toContainText("Black Linen Abaya");
  await page.getByRole("link",{name:"My Style & Profile"}).click();
  await expect(page.getByText("Ready",{exact:true})).toBeVisible();
  await page.getByLabel("Catalog section").selectOption("men");
  await page.getByLabel("Default budget").fill("457");
  await page.getByRole("button",{name:"Save preferences"}).click();
  await expect(page.getByText("Profile saved for this session.")).toBeVisible();
  await page.getByRole("link",{name:"Studio"}).click();
  await expect(page.getByText(/30 listings/)).toBeVisible();
  await page.getByLabel("Styling request").fill("Dinner with shoes");
  const go=page.getByRole("button",{name:"Get outfit recommendation"});
  await expect(page.getByLabel("Styling request")).toHaveValue("Dinner with shoes");
  await go.click();
  await expect(page.getByRole("heading",{name:/Look 1/})).toContainText("457.00");
  await page.getByLabel("Limit",{exact:true}).selectOption("under");
  await expect(page.getByLabel("Styling request")).toHaveValue("Dinner with shoes");
  await go.click();
  await expect(page.getByText(/No complete outfit/)).toBeVisible();
});
