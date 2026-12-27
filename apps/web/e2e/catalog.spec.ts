import {test,expect} from "@playwright/test";

test("gallery scrolls in source order and retains broken slides",async ({page})=>{
  await page.route("**/v1/catalog",async route=>{
    const response=await route.fetch();
    const json=await response.json();
    const svg="data:image/svg+xml,"+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="30"><rect width="20" height="30" fill="red"/></svg>');
    json.items[0].image_urls=[svg,"data:image/png;base64,AAAA"];
    await route.fulfill({response,json});
  });
  await page.goto("/");
  await page.getByRole("button",{name:"Sign in as demo guest"}).click();
  await page.getByText("Browse the collection").click();
  const card=page.locator("details article").first();
  const dots=card.getByRole("button",{name:/Go to photo/});
  await expect(dots.first()).toHaveAttribute("aria-current","true");
  await card.getByRole("button",{name:"Next photo"}).click();
  await expect(dots.last()).toHaveAttribute("aria-current","true");
  await expect(card.getByText("Photo unavailable")).toBeInViewport();
  await card.getByRole("button",{name:"Previous photo"}).click();
  await expect(card.getByRole("img")).toBeInViewport({ratio:0.8});
  await card.getByRole("button",{name:"Previous photo"}).click();
  await expect(dots.last()).toHaveAttribute("aria-current","true");
  await dots.first().click();
  await expect(dots.first()).toHaveAttribute("aria-current","true");
});

test("research snapshot, saved sizes and strict budget",async ({page})=>{
  await page.goto("/");
  await page.getByRole("button",{name:"Sign in as demo guest"}).click();
  await expect(page.getByText(/30 listings/)).toBeVisible({timeout:20000});
  await page.getByText("Browse the collection").click();
  await expect(page.locator("details article")).toHaveCount(30);
  await page.getByLabel("Search catalog").fill("TALLA-W-009");
  await expect(page.locator("details article")).toContainText("Black Linen Abaya");
  await page.getByRole("link",{name:"My Style & Profile"}).click();
  await expect(page.getByLabel("Catalog section")).toBeEnabled();
  await page.getByLabel("Catalog section").selectOption("men");
  await page.getByLabel("Default budget").fill("457");
  await expect(page.getByLabel("Catalog section")).toHaveValue("men");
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
