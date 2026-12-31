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

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type !== "APPLY_PILOT_LOAD_PROFILE") return undefined;

  Promise.all([
    getJson("/profile"),
    getJson("/profile/experiences"),
    getJson("/profile/education"),
    getJson("/profile/skills"),
  ])
    .then(([profile, experiences, education, skills]) => {
      sendResponse({ ok: true, data: { profile, experiences, education, skills } });
    })
    .catch((error) => {
      sendResponse({
        ok: false,
        error: error instanceof Error ? error.message : "Could not connect to ApplyPilot.",
      });
    });

  return true;
});
