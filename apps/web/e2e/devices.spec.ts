import {test,expect} from "@playwright/test";

test.use({launchOptions:{args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]}});

test("manual preview and bounded media controls with local fake devices",async ({page})=>{
  await page.route("**/v1/me",async route=>route.fulfill({
    json:{provider:"gemini",manual:true,profile:{uid:"fixture"}}
  }));
  await page.route("**/v1/sessions",route=>route.fulfill({json:{sessionId:"fixture"}}));
  await page.route("**/v1/consents",route=>{
    expect(route.request().postDataJSON()).toMatchObject({microphone:true,camera:true,policyVersion:"manual-1"});
    return route.fulfill({json:{consentId:"local"}});
  });
  await page.route("**/v1/sessions/fixture/tickets",route=>route.fulfill({json:{ticket:"fixture"}}));
  let packets=0, frames=0, started=false;
  await page.routeWebSocket("**/v1/sessions/fixture/live",ws=>{
    started=true;
    ws.onMessage(message=>{
      if(typeof message==="string"){
        if(JSON.parse(message).type==="auth") ws.send(JSON.stringify({type:"session.started",payload:{}}));
      }else if(message[0]===1 && message.length===641) packets++;
      else if(message[0]===2 && message[1]===255 && message[2]===216) frames++;
    });
  });
  await page.goto("/");
  const click=(name:string)=>page.getByRole("button",{name,exact:true}).click();
  await click("Sign in as demo guest");
  await click("Enable microphone");
  await click("Enable camera");
  await expect(page.locator("video")).toBeVisible();
  expect(started).toBe(false);
  await page.getByRole("checkbox",{name:/I consent/}).check();
  await click("Start Gemini Live");
  await expect.poll(()=>packets).toBeGreaterThan(5);
  await expect.poll(()=>frames).toBeGreaterThan(0);
  await click("Mute");
  await click("Pause camera");
  await expect(page.getByRole("button",{name:"Unmute"})).toBeVisible();
  await click("End call");
  await expect(page.locator("video")).toHaveJSProperty("srcObject",null);
  await expect(page.getByText("Manual test allowance used.")).toBeVisible();
});
