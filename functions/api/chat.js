export async function onRequestPost({ request, env }) {
  const json = (data, status = 200) =>
    Response.json(data, {
      status,
      headers: { "Cache-Control": "no-store" }
    });

  try {
    if (request.method !== "POST") {
      return json({ error: "Method not allowed." }, 405);
    }

    if (!env.GEMINI_API_KEY) {
      return json({ error: "AI service is not configured. Please contact DARKSTAR support." }, 503);
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: "Invalid request format." }, 400);
    }

    const message = typeof body?.message === "string" ? body.message.trim() : "";
    if (!message || message.length > 1200) {
      return json({ error: "Please enter a message between 1 and 1200 characters." }, 400);
    }

    const payload = {
      systemInstruction: {
        parts: [{
          text: "You are DARKSTAR's helpful AI assistant. Explain DARKSTAR services including AI automation, custom software, SaaS, logistics and digital growth. Be professional, honest, concise and helpful. Never claim a service is completed unless confirmed. If asked about pricing or availability, explain that the team must confirm details."
        }]
      },
      contents: [{ role: "user", parts: [{ text: message }] }],
      generationConfig: { temperature: 0.7, maxOutputTokens: 700 }
    };

    const endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent";
    let providerResponse;

    // Retry transient provider/rate-limit failures once; never retry client errors.
    for (let attempt = 0; attempt < 2; attempt++) {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 45000);

      try {
        providerResponse = await fetch(endpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "x-goog-api-key": env.GEMINI_API_KEY
          },
          body: JSON.stringify(payload),
          signal: controller.signal
        });
      } catch (error) {
        if (attempt === 0) {
          // Google can occasionally take longer during temporary capacity spikes.
          await new Promise(resolve => setTimeout(resolve, 1200));
          continue;
        }
        return json({
          error: error?.name === "AbortError"
            ? "The AI service took too long to respond. Please try again."
            : "Could not reach the AI service. Please try again shortly."
        }, 504);
      } finally {
        clearTimeout(timeout);
      }

      if (providerResponse.ok || providerResponse.status < 500 && providerResponse.status !== 429) {
        break;
      }
      if (attempt === 0) {
        await new Promise(resolve => setTimeout(resolve, 1000));
      }
    }

    let result;
    try {
      result = await providerResponse.json();
    } catch {
      return json({ error: "The AI service returned an unreadable response. Please try again." }, 502);
    }

    if (!providerResponse.ok) {
      const status = providerResponse.status;
      if (status === 400) {
        return json({ error: "The AI service could not process that message. Please rephrase it." }, 400);
      }
      if (status === 401 || status === 403) {
        return json({ error: "The AI service credentials need attention. Please contact DARKSTAR support." }, 503);
      }
      if (status === 429) {
        return json({ error: "The AI service is busy right now. Please wait a moment and try again." }, 429);
      }
      console.error("DARKSTAR Gemini API error", { httpStatus: status, providerStatus: result?.error?.status || null, providerMessage: result?.error?.message || null });
      return json({ error: "Gemini API request failed (HTTP " + status + (result?.error?.status ? ", " + result.error.status : "") + ").", diagnostic: result?.error?.message || "No provider error message was returned." }, 502);
    }

    const reply = result?.candidates?.[0]?.content?.parts
      ?.map(part => typeof part.text === "string" ? part.text : "")
      .join("")
      .trim();

    if (!reply) {
      return json({ error: "The AI did not return a text answer. Please try asking another way." }, 502);
    }

    return json({ reply });
  } catch {
    return json({ error: "An unexpected chat error occurred. Please try again." }, 500);
  }
}
