import {test,expect,type Page} from "@playwright/test";
import {writeFileSync,mkdirSync} from "node:fs";
test.use({launchOptions:{args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]}});
const look={sessionId:"mock",outfitId:"one",version:1,rank:1,constraints:{owned:[],requested:[]},outfits:[{rank:1,total_minor:32000,reason:"Mock dinner look",items:["Shirt","Trousers","Shoes"].map((name,i)=>({name,brand:"Sample",product_id:"p"+i,retailer:"Demo",category:name,primary_color:"black",image_urls:[],price_minor:10000,url:"#",sizes:["M"]}))}]};
async function enter(page:Page){
 await page.route("http://127.0.0.1:8015/v1/**",async route=>{
  const req=route.request(),path=new URL(req.url()).pathname.slice(3);
  const token=req.headers().authorization?.split(".")[1];
  const uid=token?JSON.parse(Buffer.from(token,"base64url").toString()).sub:"";
  const responses:Record<string,unknown>={"/me":{profile:{uid}},"/shopping":{id:"mock",lines:[],events:[]},"/catalog":{items:[]},"/outfits/recommend":look,
    "/sessions":{sessionId:"mock"},"/consents":{consentId:"mock"},"/sessions/mock/tickets":{ticket:"mock"}};
  await route.fulfill({json:responses[path]||{}});
 });
 await page.goto("/");
 await page.getByLabel("I accept the privacy policy").check();
 await page.getByRole("button",{name:"Continue as guest",exact:true}).click();
 await page.getByLabel("Start call").waitFor();
 await page.evaluate(()=>document.fonts.ready.then(()=>true));
}
async function rectangles(page:Page){
 return page.evaluate(()=>({
   size:[document.documentElement.scrollWidth,document.documentElement.scrollHeight,scrollX,scrollY],
   boxes:[...document.querySelectorAll(".studio,.studio-pair,.call-panel,.video,.controls,.control,.transcript,[role=log],.outfit-panel,.look-strip article,.preview-panel,#studio-bag,.manual-look")].map(el=>[el.className,el.getBoundingClientRect().toJSON()]),
   gap:getComputedStyle(document.querySelector(".studio-pair")!).gap
 }));
}
for(const [device,width,height] of [["desktop",1440,900],["mobile",390,844]] as const){
 test(device+" layout",async({page})=>{
  await page.setViewportSize({width,height});
  await enter(page);
  for(const state of ["entry","look"]){
   if(state==="look"){
    await page.locator(".manual-look > summary").click();
    await page.getByRole("button",{name:"Get outfit recommendation"}).click();
    await page.getByText("Try it on",{exact:true}).waitFor();
    await page.locator(".manual-look > summary").click();
    await page.evaluate(()=>scrollTo(0,0));
   }
   await page.waitForTimeout(500);
   await expect(page.locator(".studio-coach")).toBeVisible();
   const current=await rectangles(page);
   const dir=process.env.STUDIO_CAPTURE;
   if(dir){
    mkdirSync(dir,{recursive:true});
    const base=dir+"/"+device+"-"+state;
    writeFileSync(base+".json",JSON.stringify(current,null,2));
    await page.screenshot({path:base+".png",animations:"disabled"});
   }
   await page.addStyleTag({content:"#studio-coach-root{display:none!important}"});
   expect(await rectangles(page)).toEqual(current);
   await page.evaluate(()=>document.querySelectorAll("style").forEach(s=>{if(s.textContent?.startsWith("#studio-coach-root{display:none"))s.remove()}));
  }
 });
}

test("dismiss, cycle examples, restore progress and respect reduced motion",async({page})=>{
 await page.emulateMedia({reducedMotion:"reduce"});
 await enter(page);
 const card=page.locator(".studio-coach");
 await expect(card).toBeVisible();
 await expect(page.locator(".control.phone")).toHaveCSS("width","40px");
 expect(await page.locator(".control.phone").evaluate(el=>getComputedStyle(el,"::after").animationName)).toBe("none");
 await page.getByRole("button",{name:"Dismiss hint"}).focus();
 await page.keyboard.press("Enter");
 await expect(card).toContainText("Dubai dinner");
 await expect(card).toBeVisible();
 if(process.env.STUDIO_CAPTURE)await page.screenshot({path:process.env.STUDIO_CAPTURE+"/conversation.png",animations:"disabled"});
 for(const text of ["work","black trousers","modest","Dubai dinner"]){
  await page.getByRole("button",{name:"Next example"}).click();
  await expect(card).toContainText(text);
  const box=await card.boundingBox();
  expect(box!.height).toBeLessThan(100);
  expect(box!.y).toBeGreaterThan((await page.locator(".call-panel").boundingBox())!.height);
 }
 await page.keyboard.press("Escape");
 await expect(card).toHaveCount(0);
 await page.reload();
 await page.getByLabel("Start call").waitFor();
 await expect(card).toHaveCount(0);
});

test("mock connection, greeting, failure and recommendation progression",async({page})=>{
 await page.routeWebSocket("**/sessions/mock/live",ws=>{
  ws.onMessage(data=>{
   if(typeof data==="string" && JSON.parse(data).type==="auth"){
    ws.send(JSON.stringify({type:"session.started",payload:{status:"real"}}));
    ws.send(JSON.stringify({type:"caption.delta",payload:{speaker:"agent",text:"Mock greeting"}}));
   }
  });

 });
 await enter(page);
 const card=page.locator(".studio-coach");
 await expect(card).toBeVisible();
 expect(await page.locator(".control.phone").evaluate(el=>getComputedStyle(el,"::after").animationIterationCount)).toBe("4");
 await page.getByLabel("Start call").click();
 await expect(card).toContainText("Try saying");
 await expect(card).toBeVisible();
 await expect(page.getByRole("log")).toContainText("Mock greeting");
 expect(await page.locator(".control.phone").evaluate(el=>getComputedStyle(el,"::after").animationName)).toBe("none");
 await page.getByLabel("End call").click();
 await page.route("**/v1/sessions",route=>route.fulfill({status:503,json:{safeMessage:"Mock failure"}}));
 await page.getByLabel("Start call").click();
 await expect(page.locator(".call-status")).toContainText("Mock failure");
 await expect(card).toContainText("Try saying");
 await page.locator(".manual-look > summary").click();
 await page.getByRole("button",{name:"Get outfit recommendation"}).click();
 await page.locator(".manual-look > summary").click();
 await page.evaluate(()=>scrollTo(0,0));
 await expect(card).toContainText("Make it yours");
 await expect(card).toBeVisible();
 await page.keyboard.press("Escape");
 await expect(card).toContainText("See how");
 await expect(card).toBeVisible();
 await page.keyboard.press("Escape");
 await expect(card).toContainText("Love this");
 await expect(card).toBeVisible();
 await page.getByRole("button",{name:/Shopping bag,/}).click();
 await expect(page.locator("#bag-drawer")).toBeVisible();
 await expect(card).toHaveCount(0);
 await page.getByLabel("Close shopping bag").click({timeout:5000});
 await expect(card).toBeVisible();
 await page.keyboard.press("Escape");
 await expect(card).toHaveCount(0);
});

test("resize, scroll and dialog suppression",async({page})=>{
 await enter(page);
 const card=page.locator(".studio-coach");
 for(const width of [1440,390,360,320,768]){
  await page.setViewportSize({width,height:844});
  await expect(card).toBeVisible();
  await expect.poll(()=>page.evaluate(()=>{
   const a=document.querySelector(".studio-coach")!.getBoundingClientRect();
   const b=document.querySelector(".control.phone")!.getBoundingClientRect();
   const tip=parseFloat(getComputedStyle(document.querySelector(".studio-coach")!).getPropertyValue("--tip"));
   return a.x>=0 && a.right<=innerWidth && (a.bottom<=b.top || innerWidth<=320 && a.top>=b.bottom) && Math.abs(a.x+tip-b.x-b.width/2)<2;
  })).toBe(true);
 }
 await page.setViewportSize({width:390,height:844});
 await page.evaluate(()=>window.scrollBy(0,36));
 await expect(card).toBeVisible();
 await page.evaluate(()=>{const d=document.createElement("dialog");document.querySelector(".studio")!.appendChild(d);d.showModal()});
 await expect(card).toHaveCount(0);
 await page.keyboard.press("Escape");
 await expect(card).toBeVisible();
 await page.evaluate(()=>scrollTo(0,0));
 await page.getByLabel("Dismiss hint").click();
 await expect(card).toContainText("Try saying");
 await expect(card).toBeVisible();
 if(process.env.STUDIO_CAPTURE)await page.screenshot({path:process.env.STUDIO_CAPTURE+"/mobile-conversation.png",animations:"disabled"});
});


test("blocked onboarding storage and a different guest",async({page})=>{
 await page.addInitScript(()=>{
  const original=Storage.prototype.setItem;
  Storage.prototype.setItem=function(key,value){
   if(key.startsWith("talla:coach:"))throw new DOMException("Blocked");
   return original.call(this,key,value);
  };
 });
 await enter(page);
 await page.getByLabel("Dismiss hint").click();
 await expect(page.locator(".studio-coach")).toContainText("Try saying");
 await page.getByRole("button",{name:"Sign out"}).click();
 await expect(page.locator("#studio-coach-root")).toHaveCount(0);
 await page.getByLabel("I accept the privacy policy").check();
 await page.getByRole("button",{name:"Continue as guest",exact:true}).click();
 await expect(page.locator(".studio-coach")).toContainText("Start your styling session");
});

test("a replacement completes the edit hint without dismissal",async({page})=>{
 await enter(page);
 await page.route("**/sessions/mock/looks",route=>route.fulfill({json:{...look,version:2,outfitId:"two"}}));
 await page.locator(".manual-look > summary").click();
 await page.getByRole("button",{name:"Get outfit recommendation"}).click();
 await expect(page.locator(".studio-coach")).toContainText("Make it yours");
 await page.getByLabel("Replace Shirt").click({timeout:5000});
 await expect(page.locator(".studio-coach")).toContainText("See how it looks");
});
