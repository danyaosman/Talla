"use client";
import { initializeApp, getApps } from "firebase/app";
import { connectAuthEmulator, initializeAuth, inMemoryPersistence, getAuth } from "firebase/auth";

export const api = process.env.NEXT_PUBLIC_PREVIEW==="1" ? "http://127.0.0.1:8014/v1" : process.env.NEXT_PUBLIC_MANUAL === "1" ? "http://127.0.0.1:8013/v1" : process.env.NEXT_PUBLIC_STUDIO_TEST === "1" ? "http://127.0.0.1:8012/v1" : process.env.NEXT_PUBLIC_LAB === "1" ? "http://127.0.0.1:8011/v1" : "http://127.0.0.1:8000/v1";
export function localAuth() {
  if (location.hostname !== "127.0.0.1") throw Error("Use loopback");
  if (getApps().length) return getAuth();
  const app = initializeApp({projectId: "demo-talla", apiKey: "demo-only"});
  const auth = initializeAuth(app, {persistence: inMemoryPersistence});
  connectAuthEmulator(auth, "http://127.0.0.1:9099");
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
  });
  if (!response.ok) {
    const error=await response.json().catch(()=>null);
    throw Error(error?.safeMessage || "Unable to complete the request. Check the session.");
  }
  return response;
}

export async function request(path: string, method = "GET", body?: unknown) {
  const response=await privateRequest(path,method,body);
  return response.status === 204 ? null : response.json();
}
