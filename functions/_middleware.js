const COOKIE_NAME = "ds_admin_session";
const SESSION_SECONDS = 12 * 60 * 60;

function b64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function fromB64url(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  const binary = atob(padded);
  return Uint8Array.from(binary, char => char.charCodeAt(0));
}

async function signingKey(secret) {
  return crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"]
  );
}

async function makeSession(secret, expiresAt) {
  const key = await signingKey(secret);
  const payload = String(expiresAt);
  const signature = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(payload));
  return payload + "." + b64url(new Uint8Array(signature));
}

async function validSession(token, secret) {
  if (!token || !secret) return false;
  const parts = token.split(".");
  if (parts.length !== 2 || !/^\d{10,}$/.test(parts[0])) return false;
  const expiresAt = Number(parts[0]);
  if (!Number.isSafeInteger(expiresAt) || expiresAt <= Math.floor(Date.now() / 1000)) return false;
  try {
    const key = await signingKey(secret);
    return await crypto.subtle.verify(
      "HMAC",
      key,
      fromB64url(parts[1]),
      new TextEncoder().encode(parts[0])
    );
  } catch {
    return false;
  }
}

function getCookie(request, name) {
  const header = request.headers.get("Cookie") || "";
  for (const part of header.split(";")) {
    const index = part.indexOf("=");
    if (index < 0) continue;
    if (part.slice(0, index).trim() === name) return part.slice(index + 1).trim();
  }
  return "";
}

function safeEqual(a, b) {
  const left = new TextEncoder().encode(a);
  const right = new TextEncoder().encode(b);
  if (left.length !== right.length) return false;
  let diff = 0;
  for (let i = 0; i < left.length; i++) diff |= left[i] ^ right[i];
  return diff === 0;
}

function pageResponse(html, status = 200, headers = {}) {
  return new Response(html, {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "no-referrer",
      ...headers
    }
  });
}

function loginPage(message = "") {
  const alert = message
    ? '<p role="alert" style="color:#ff9b8e;margin:12px 0">' + message + '</p>'
    : "";
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>DARKSTAR Admin Login</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#090909;color:#f4f1e9;font:15px Arial,sans-serif;padding:20px}
main{width:min(100%,390px);background:#121212;border:1px solid #292929;border-radius:16px;padding:30px}
.brand{color:#d8b15e;font-size:25px;font-weight:900;letter-spacing:4px}p{color:#aaa;line-height:1.5}
label{display:block;margin:22px 0 8px;color:#ddd;font-size:13px}
input{width:100%;padding:14px;background:#090909;border:1px solid #444;border-radius:8px;color:white;font-size:16px}
button{width:100%;margin-top:16px;padding:14px;background:#d8b15e;border:0;border-radius:8px;color:#090909;font-weight:800;font-size:15px}
small{display:block;margin-top:18px;color:#777;line-height:1.5}
</style></head><body><main><div class="brand">DARKSTAR</div><p>Secure Admin Console</p>
<form method="post" action="/admin/login">
<label for="password">Admin password</label><input id="password" name="password" type="password" autocomplete="current-password" required maxlength="256" autofocus>
${alert}<button type="submit">Sign in securely</button></form>
<small>Authorized access only. Sessions expire after 12 hours.</small></main></body></html>`;
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const path = url.pathname;
  const isAdminPath = path === "/admin" || path.startsWith("/admin/");
  if (!isAdminPath) return context.next();

  const isLogin = path === "/admin/login";
  const isLogout = path === "/admin/logout";

  if (isLogin && request.method === "GET") {
    return pageResponse(loginPage());
  }

  if (isLogout) {
    return new Response(null, {
      status: 303,
      headers: {
        "Location": "/admin/login",
        "Set-Cookie": COOKIE_NAME + "=; Path=/admin; HttpOnly; Secure; SameSite=Strict; Max-Age=0",
        "Cache-Control": "no-store"
      }
    });
  }

  if (isLogin && request.method === "POST") {
    if (!env.ADMIN_PASSWORD || !env.ADMIN_SESSION_SECRET) {
      return pageResponse(loginPage("Admin security is not configured yet. Contact the site owner."), 503);
    }
    const length = Number(request.headers.get("Content-Length") || "0");
    if (length > 4096) return pageResponse(loginPage("Invalid request."), 413);
    const form = new URLSearchParams(await request.text());
    const supplied = form.get("password") || "";
    if (!safeEqual(supplied, env.ADMIN_PASSWORD)) {
      return pageResponse(loginPage("Incorrect password. Please try again."), 401);
    }
    const expiresAt = Math.floor(Date.now() / 1000) + SESSION_SECONDS;
    const token = await makeSession(env.ADMIN_SESSION_SECRET, expiresAt);
    return new Response(null, {
      status: 303,
      headers: {
        "Location": "/admin/",
        "Set-Cookie": COOKIE_NAME + "=" + token + "; Path=/admin; HttpOnly; Secure; SameSite=Strict; Max-Age=" + SESSION_SECONDS,
        "Cache-Control": "no-store"
      }
    });
  }

  if (!env.ADMIN_PASSWORD || !env.ADMIN_SESSION_SECRET) {
    return new Response("Admin authentication is not configured. Set ADMIN_PASSWORD and ADMIN_SESSION_SECRET in Cloudflare Pages secrets.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" }
    });
  }

  const token = getCookie(request, COOKIE_NAME);
  if (!(await validSession(token, env.ADMIN_SESSION_SECRET))) {
    return new Response(null, {
      status: 302,
      headers: { "Location": "/admin/login", "Cache-Control": "no-store" }
    });
  }

  const response = await context.next();
  const secured = new Response(response.body, response);
  secured.headers.set("Cache-Control", "no-store");
  secured.headers.set("X-Content-Type-Options", "nosniff");
  secured.headers.set("X-Frame-Options", "DENY");
  secured.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  return secured;
}
