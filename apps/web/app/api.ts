"use client";
import { initializeApp, getApps } from "firebase/app";
import { connectAuthEmulator, initializeAuth, indexedDBLocalPersistence, getAuth } from "firebase/auth";

export const api = "http://127.0.0.1:8015/v1";
export function localAuth() {
  if (location.hostname !== "127.0.0.1") throw Error("Use loopback");
  if (getApps().length) return getAuth();
  const app = initializeApp({projectId: "demo-talla", apiKey: "demo-only"});
  const auth = initializeAuth(app, {persistence: indexedDBLocalPersistence});
  connectAuthEmulator(auth, "http://127.0.0.1:9099",{disableWarnings:true});
  return auth;
}

export async function privateRequest(path:string,method="GET",body?:unknown,uploadConsent?:string) {
  const token = await localAuth().currentUser?.getIdToken();
  if (!token) throw Error("Sign in again");
  const response = await fetch(api + path, {
    method, cache: "no-store",
    headers: {Authorization: "Bearer " + token,
      ...(uploadConsent?{"Upload-Consent-Id":uploadConsent}:{"Content-Type":"application/json"}),
      "Idempotency-Key": crypto.randomUUID()},
    body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body)
  }).catch((error:unknown)=>{
    if(error instanceof TypeError)throw new TypeError(path==="/shopping/confirm"
      ?"We lost the connection. Check order status before trying again."
      :"We could not reach the Studio. Check your connection and refresh.");
    throw error;
  });
  if (!response.ok) {
    const error=await response.json().catch(()=>null);
    const message=error?.safeMessage;
    const help:Record<string,string>={
      "Director failed or returned an invalid selection":"I couldn't put this selection together. Try a different piece or budget.",
      "Invalid preview response.":"The preview could not be verified. Check its status before trying again.",
      "Session expired.":"Your session ended. Start a new styling session to continue.",
      "Gemini preview unavailable.":"Try-on is unavailable right now. Keep your selection and try again later.",
      "Shopify rejected the query. Check app permissions and API version.":"Shopify declined this request. Ask the store owner to check app permissions and API version."
    };
    throw Error(help[message] || message || "We couldn't finish that request. Refresh the Studio and check your selection.");
  }
  return response;
}

export async function request(path: string, method = "GET", body?: unknown) {
  const response=await privateRequest(path,method,body);
  return response.status === 204 ? null : response.json();
}
