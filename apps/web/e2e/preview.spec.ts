import {test,expect,Page} from "@playwright/test";

test.use({launchOptions:{args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]}});

async function open(page:Page){
  await page.goto("/");
  await page.getByText("Sign in as demo guest").click();
  await expect(page.getByText(/30 listings/)).toBeVisible({timeout:20000});
  await page.getByLabel("Styling request").fill("Men casual separates");
  await page.getByText("Get outfit recommendation").click();
  await page.getByText("Try it on",{exact:true}).click();
  await expect(page.getByText(/Simulation only/)).toBeVisible();
}

async function shot(page:Page,name:string){
  if(!process.env.VTO_SCREENSHOTS)return;
  const box=page.locator(".outfit-panel");
  await box.scrollIntoViewIfNeeded();
  await box.screenshot({mask:[box.locator(".product-gallery")],maskColor:"#e6dbce",path:"../../docs/screenshots/"+name+".png"});
}

test("private upload, confirmation, mock result and replacement",async({page})=>{
  await open(page);
  const input=page.locator('input[type="file"]');
  const fixture=await page.evaluate(()=>{
    const c=document.createElement("canvas"); c.width=320;c.height=420;
    const ctx=c.getContext("2d")!;
    ctx.fillStyle="#f3dfcc";ctx.fillRect(0,0,320,420);
    ctx.fillStyle="#703348";ctx.beginPath();ctx.arc(160,180,80,0,Math.PI*2);ctx.fill();
    ctx.fillStyle="#fff";ctx.textAlign="center";ctx.font="20px Georgia";ctx.fillText("Test image",160,188);
    ctx.fillStyle="#703348";ctx.fillText("No personal photo",160,320);
    return c.toDataURL().split(",")[1];
  });
  const file={name:"fixture.png",mimeType:"image/png",buffer:Buffer.from(fixture,"base64")};
  await input.setInputFiles(file);
  const confirm=page.getByRole("button",{name:"Confirm reference"});
  await expect(confirm).toBeDisabled();
  await shot(page,"reference");
  await page.getByLabel(/I authorize processing/).check();
  await confirm.click();
  const generate=page.getByRole("button",{name:"Generate simulated preview"});
  await expect(generate).toBeDisabled();
  await page.getByLabel(/Use my confirmed reference/).check();
  let requests=0;
  page.on("request",r=>{if(r.url().endsWith("/tryons") && r.method()==="POST")requests++;});
  await generate.dblclick();
  await expect(page.getByText(/Request received/)).toBeVisible();
  await page.getByText("Compare before and after").click();
  await expect(page.getByAltText("Before")).toBeVisible();
  await expect(page.getByAltText("Outfit preview")).toBeVisible();
  expect(requests).toBe(1);
  await shot(page,"mock-result");
  await input.setInputFiles(file);
  await page.getByLabel(/I authorize processing/).check();
  await confirm.click();
  await expect(page.getByAltText("Confirmed reference")).toBeVisible();
  await expect(page.getByAltText("Outfit preview")).toHaveCount(0);
  await page.getByText("Delete reference and previews").click();
  await expect(page.getByAltText("Confirmed reference")).toHaveCount(0);
});

test("explicit camera capture, retake and discard",async({page})=>{
  await open(page);
  await page.getByText("Use camera",{exact:true}).click();
  const video=page.locator(".tryon video");
  await expect.poll(()=>video.evaluate((v:HTMLVideoElement)=>v.videoWidth)).toBeGreaterThan(0);
  await page.getByText("Capture photograph").click();
  await expect(page.getByAltText("Unconfirmed reference")).toBeVisible();
  await page.getByText("Retake").click();
  await expect(video).toBeVisible();
  await page.getByText("Close camera").click();
  await page.getByRole("button",{name:"Discard",exact:true}).click();
  await expect(page.getByAltText("Unconfirmed reference")).toHaveCount(0);
});

test("invalid file, outfit replacement and conversational preparation",async({page})=>{
  await open(page);
  await page.locator('input[type="file"]').setInputFiles({name:"bad.png",mimeType:"image/png",buffer:Buffer.from("bad")});
  await page.getByLabel(/I authorize processing/).check();
  await page.getByText("Confirm reference").click();
  await expect(page.locator(".tryon").getByRole("alert")).toContainText(/corrupted/);
  const product=page.locator(".outfit-panel article h4");
  const name=await product.innerText();
  await page.getByText("Replace this item",{exact:true}).click();
  await expect(product).not.toHaveText(name);
  await page.getByLabel("Styling request").fill("Show me how this would look on me");
  await page.getByText("Get outfit recommendation").click();
  await expect(page.getByText(/Simulation only/)).toBeVisible();
});


test("discard pending preview and prevent stale publication",async({page})=>{
  await open(page);
  await page.getByText("Use camera",{exact:true}).click();
  await expect.poll(()=>page.locator(".tryon video").evaluate((v:HTMLVideoElement)=>v.videoWidth)).toBeGreaterThan(0);
  await page.getByText("Capture photograph").click();
  await page.getByLabel(/I authorize processing/).check();
  await page.getByText("Confirm reference").click();
  await page.getByLabel(/Use my confirmed reference/).check();
  await page.getByText("Generate simulated preview").click();
  await page.getByText("Cancel and discard").click();
  await expect(page.getByText(/Preview discarded/)).toBeVisible();
  await page.getByText("Replace this item",{exact:true}).click();
  await page.getByText("Try it on",{exact:true}).click();
  await expect(page.getByAltText("Confirmed reference")).toBeVisible();
  await expect(page.getByAltText("Outfit preview")).toHaveCount(0);
  await expect(page.getByText("Generate simulated preview")).toBeDisabled();
});
