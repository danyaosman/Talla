import {test,expect} from "@playwright/test";

test("synthetic studio call, captions, interruption and end", async ({page})=>{
  const long = process.env.SOAK === "1";
  test.setTimeout(long ? 330000 : 60000);
  const errors:string[]=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto("/");
  const click = (name:string)=>page.getByRole("button",{name}).click();
  await click("Sign in as demo guest");
  await expect(page.getByRole("button",{name:"Start test call"})).toBeDisabled({timeout:15000});
  await page.getByRole("checkbox",{name:/I agree/}).check();
  await click("Start test call");
  await click("Audio sample");
  await click("Camera sample");
  await expect(page.getByRole("log")).toContainText("Audio sample received");
  await click("Mock styling request");
  await expect(page.getByRole("log")).toContainText("under AED 500");
  await expect(page.getByRole("heading",{name:/Look 1/})).toContainText("457.00");
  await expect(page.getByText(/Look 1 validated/)).toBeVisible();
  const outfit=page.getByRole("region",{name:"Recommended outfit"});
  const first=await outfit.locator("h4").innerText();
  await outfit.getByRole("button",{name:"Next item"}).click();
  await expect(outfit.locator("h4")).not.toHaveText(first);
  await outfit.getByRole("button",{name:"Previous item"}).click();
  await expect(outfit.locator("h4")).toHaveText(first);
  await expect(outfit.getByRole("button",{name:"Try it on"})).toBeEnabled();
  const panel=await outfit.boundingBox(), captions=await page.getByRole("log").boundingBox();
  expect(captions!.y).toBeGreaterThan(panel!.y+panel!.height);
  await page.getByLabel("Message the mock stylist").fill("Men dinner with shoes under AED 457");
  await click("Send request");
  await expect(page.getByText(/No complete outfit/).first()).toBeVisible();
  await expect(page.getByRole("heading",{name:/Look 1/})).toHaveCount(0);
  await click("Interrupt");
  await expect(page.getByText("Interruption received")).toBeVisible();
  await expect(page.getByRole("log")).toContainText("Camera sample received");
  if(long) {
    await page.waitForTimeout(240000);
    const stats=await page.locator("output").innerText();
    console.log(stats);
    const [audio,frames]=stats.match(/\d+/g)!.map(Number);
    expect(audio).toBeGreaterThan(10000);
    expect(frames).toBeGreaterThan(200);
  }
  await click("End call");
  await expect(page.getByText("Ended",{exact:true})).toBeVisible();
  await expect(page.getByRole("log")).not.toContainText("Audio sample received");
  expect(errors).toEqual([]);
});
