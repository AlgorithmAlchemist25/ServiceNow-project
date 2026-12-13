import assert from "node:assert/strict";
import test from "node:test";
import { ApiError, apiRequest } from "./api.ts";

const originalFetch = globalThis.fetch;
const originalBase = process.env.NEXT_PUBLIC_API_BASE_URL;

test.afterEach(() => {
  globalThis.fetch = originalFetch;
  if (originalBase === undefined) delete process.env.NEXT_PUBLIC_API_BASE_URL;
  else process.env.NEXT_PUBLIC_API_BASE_URL = originalBase;
});

test("requires an explicit API base URL and never guesses a backend host", async () => {
  delete process.env.NEXT_PUBLIC_API_BASE_URL;
  await assert.rejects(apiRequest("/api/health", null), (error: unknown) => error instanceof ApiError && error.status === 0 && error.message.includes("NEXT_PUBLIC_API_BASE_URL"));
});

test("sends bearer auth, JSON headers, and disables response caching", async () => {
  process.env.NEXT_PUBLIC_API_BASE_URL = "https://api.example.edu/";
  let requestedUrl = "";
  let requestedInit: RequestInit | undefined;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    requestedUrl = String(input);
    requestedInit = init;
    return Response.json({ ok: true });
  }) as typeof fetch;

  const result = await apiRequest<{ ok: boolean }>("/api/tickets", "test-token", { method: "POST", body: JSON.stringify({ concern: "test" }) });
  assert.deepEqual(result, { ok: true });
  assert.equal(requestedUrl, "https://api.example.edu/api/tickets");
  assert.equal(new Headers(requestedInit?.headers).get("Authorization"), "Bearer test-token");
  assert.equal(new Headers(requestedInit?.headers).get("Content-Type"), "application/json");
  assert.equal(requestedInit?.cache, "no-store");
});

test("normalizes FastAPI error details while preserving HTTP status", async () => {
  process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000";
  globalThis.fetch = (async () => Response.json({ detail: { message: "Review your recommendation." } }, { status: 409 })) as typeof fetch;
  await assert.rejects(apiRequest("/api/tickets", null), (error: unknown) => error instanceof ApiError && error.status === 409 && error.message === "Review your recommendation.");
});

test("sanitizes network failures into an actionable API error", async () => {
  process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000";
  globalThis.fetch = (async () => { throw new Error("internal connection details"); }) as typeof fetch;
  await assert.rejects(apiRequest("/api/health", null), (error: unknown) => error instanceof ApiError && error.status === 0 && !error.message.includes("internal connection details"));
});
