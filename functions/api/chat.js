
export async function onRequestPost({ request, env }) {
  try {
    if (!env.GEMINI_API_KEY) {
      return Response.json(
        { error: "Server configuration missing." },
        { status: 500 }
      );
    }

    const body = await request.json();
    const message = String(body.message || "").trim();

    if (!message || message.length > 1200) {
      return Response.json(
        { error: "Message is empty or too long." },
        { status: 400 }
      );
    }

    const apiResponse = await fetch(
      "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": env.GEMINI_API_KEY
        },
        body: JSON.stringify({
          system_instruction: {
            parts: [{
              text: "You are DARKSTAR's helpful AI assistant. Explain DARKSTAR services including AI automation, custom software, SaaS, logistics and digital growth. Be professional, honest, concise and helpful. Never claim a service is completed unless confirmed."
            }]
          },
          contents: [{
            role: "user",
            parts: [{ text: message }]
          }]
        })
      }
    );

    const result = await apiResponse.json();

    if (!apiResponse.ok) {
      return Response.json(
        { error: "AI provider request failed." },
        { status: 502 }
      );
    }

    const reply = result.candidates?.[0]?.content?.parts
      ?.map(part => part.text || "")
      .join("")
      .trim();

    if (!reply) {
      return Response.json(
        { error: "No AI response received." },
        { status: 502 }
      );
    }

    return Response.json({ reply });

  } catch (error) {
    return Response.json(
      { error: "Unable to process chat request." },
      { status: 500 }
    );
  }
}
