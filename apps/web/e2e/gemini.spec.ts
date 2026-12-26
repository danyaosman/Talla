import {test,expect} from "@playwright/test";

test("approved Gemini synthetic live run",async ({page})=>{
  test.skip(process.env.MODEL_MODE!=="real" || process.env.ALLOW_SYNTHETIC_PROBES!=="yes");
  test.setTimeout(325000);
  await page.goto("/");
  const click=(name:string)=>page.getByRole("button",{name}).click();
  await click("Sign in as demo guest");
  await expect(page.getByText(/Paid synthetic test/)).toBeVisible({timeout:20000});
  await page.getByRole("checkbox").check();
  await click("Start test call");
  await expect(page.getByText("Connected",{exact:true})).toBeVisible({timeout:20000});
  await click("Camera sample");
  await click("Audio sample");
  const start=Date.now();
  await expect(page.getByText("Connected",{exact:true})).toBeVisible();
  while(Date.now()-start<(process.env.CATALOG_LIVE==="smoke"?40000:245000)){
    await page.waitForTimeout(5000);
    await expect(page.getByText("Connected",{exact:true})).toBeVisible();
  }
  console.log(await page.locator("output").innerText());
  await click("End call");
  await expect(page.getByText("Ended",{exact:true})).toBeVisible();
});
