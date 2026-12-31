const API_BASE = "http://127.0.0.1:8000/api/v1";

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
});

async function getJson(path) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`ApplyPilot API returned ${response.status}.`);
  }
  return response.json();
}

async function postJson(path, payload) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.error?.message ?? `ApplyPilot API returned ${response.status}.`);
  }
  return response.status === 204 ? null : response.json();
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "APPLY_PILOT_REMEMBER_ANSWER") {
    postJson("/answers", message.answer)
      .then((answer) => sendResponse({ ok: true, answer }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message?.type === "APPLY_PILOT_RECORD_ANSWER_USE") {
    postJson(`/answers/${message.answerId}/use`, {})
      .then((answer) => sendResponse({ ok: true, answer }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message?.type === "APPLY_PILOT_DELETE_ANSWER") {
    fetch(`${API_BASE}/answers/${message.answerId}`, { method: "DELETE" })
      .then((response) => {
        if (!response.ok) throw new Error(`ApplyPilot API returned ${response.status}.`);
        sendResponse({ ok: true });
      })
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message?.type !== "APPLY_PILOT_LOAD_PROFILE") return undefined;

  Promise.all([
    getJson("/profile"),
    getJson("/profile/experiences"),
    getJson("/profile/education"),
    getJson("/profile/skills"),
    getJson("/answers"),
  ])
    .then(([profile, experiences, education, skills, answers]) => {
      sendResponse({ ok: true, data: { profile, experiences, education, skills, answers } });
    })
    .catch((error) => {
      sendResponse({
        ok: false,
        error: error instanceof Error ? error.message : "Could not connect to ApplyPilot.",
      });
    });

  return true;
});
