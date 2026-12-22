export async function onRequestPost({ request, env }) {
  const json = (data, status = 200) =>
    Response.json(data, { status, headers: { "Cache-Control": "no-store" } });

  try {
    if (request.method !== "POST") return json({ error: "Method not allowed." }, 405);
    if (!env.GEMINI_API_KEY) {
      return json({ error: "AI service is not configured. Please contact DARKSTAR support." }, 503);
    }

    let body;
    try { body = await request.json(); }
    catch { return json({ error: "Invalid request format." }, 400); }

    const message = typeof body?.message === "string" ? body.message.trim() : "";
    if (!message || message.length > 1200) {
      return json({ error: "Please enter a message between 1 and 1200 characters." }, 400);
    }

    const payload = {
      systemInstruction: {
        parts: [{
          text: "You are DARKSTAR's helpful AI assistant. Explain DARKSTAR services including AI automation, custom software, SaaS, logistics and digital growth. Be professional, honest, concise and helpful. OFFICIAL BUSINESS CONTACT: DARKSTAR; owner/founder: Muhammad Shakir; WhatsApp phone: +92 337 42832816; direct WhatsApp URL: https://wa.me/923374232816; address: Ovisco Heights, PWD, Islamabad, Pakistan; website: https://www.darkstar.us.mw. Whenever a visitor asks for the founder, owner, WhatsApp, phone, contact details or how to hire DARKSTAR, provide the direct WhatsApp URL https://wa.me/923374232816 and phone +92 337 42832816 clearly. Invite them to share project requirements through WhatsApp or the website contact form. Do not claim you can forward, save, submit or notify the team about chat details; no such submission tool is connected. Never invent email addresses, prices, availability, client results or delivery promises. For pricing or availability, explain that the DARKSTAR team must confirm details."
        }]
      },
      contents: [{ role: "user", parts: [{ text: message }] }],
      generationConfig: { temperature: 0.7, maxOutputTokens: 700 }
    };

    // Primary model first; use the lighter model when Gemini is temporarily unavailable.
    const models = ["gemini-3.8-flash", "gemini-3.5-flash-lite"];
    let lastStatus = 503;
    let lastProviderError = null;
    let result = null;

    for (const model of models) {
      let shouldFallback = false;

      for (let attempt = 0; attempt < 2; attempt++) {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 30000);
        let response;

        try {
          response = await fetch(
            "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent",
            {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "x-goog-api-key": env.GEMINI_API_KEY
              },
              body: JSON.stringify(payload),
              signal: controller.signal
            }
          );
        } catch (error) {
          lastStatus = error?.name === "AbortError" ? 504 : 503;
          lastProviderError = error?.name === "AbortError" ? "Request timed out." : "Network connection failed.";
          if (attempt === 0) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            continue;
          }
          shouldFallback = true;
          break;
        } finally {
          clearTimeout(timeout);
        }

        if (response.ok) {
          try { result = await response.json(); }
          catch {
            lastStatus = 502;
            lastProviderError = "Provider returned invalid JSON.";
            shouldFallback = true;
            break;
          }
          break;
        }

        lastStatus = response.status;
        let errorBody = {};
        try { errorBody = await response.json(); } catch {}
        lastProviderError = errorBody?.error?.message || "Provider request failed.";

        if (response.status === 400) {
          return json({ error: "The AI service could not process that message. Please rephrase it." }, 400);
        }
        if (response.status === 401 || response.status === 403) {
          return json({ error: "The AI service credentials need attention. Please contact DARKSTAR support." }, 503);
        }

        if (response.status === 429 || response.status >= 500) {
          if (attempt === 0) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            continue;
          }
          shouldFallback = true;
          break;
        }

        return json({ error: "The AI service could not complete this request. Please try again." }, 502);
      }

      if (result) break;
      if (!shouldFallback) break;
    }

    if (!result) {
      console.error("DARKSTAR Gemini models unavailable", { httpStatus: lastStatus, providerMessage: lastProviderError });
      if (lastStatus === 429) {
        return json({ error: "AI service is busy. Please wait a moment and try again." }, 429);
      }
      return json({ error: "DARKSTAR AI is temporarily unavailable. Please try again shortly or contact us on WhatsApp." }, 503);
    }

    const reply = result?.candidates?.[0]?.content?.parts
      ?.map(part => typeof part.text === "string" ? part.text : "")
      .join("")
      .trim();

    if (!reply) return json({ error: "The AI did not return a text answer. Please try asking another way." }, 502);
    return json({ reply });
  } catch (error) {
    console.error("DARKSTAR chat handler error", error?.message || "Unknown error");
    return json({ error: "An unexpected chat error occurred. Please try again." }, 500);
  }
}
