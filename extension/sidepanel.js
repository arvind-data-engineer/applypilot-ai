const statusNode = document.querySelector("#status");
const suggestionsNode = document.querySelector("#suggestions");
const formInfoNode = document.querySelector("#form-info");
const profileChipNode = document.querySelector("#profile-chip");
const profileNameNode = document.querySelector("#profile-name");
const profileInitialNode = document.querySelector("#profile-initial");
const historyTitleNode = document.querySelector("#answer-history-title");
const historyListNode = document.querySelector("#answer-history-list");
const fillButton = document.querySelector("#fill");
let profileData = null;
let suggestions = [];

const directRules = [
  ["email", /\bemail\b|e-mail/],
  ["phone", /\bphone\b|mobile|telephone/],
  ["full_name", /full.?name|your name|legal name|^name$/],
  ["city", /\bcity\b|town/],
  ["state", /\bstate\b|province/],
  ["country", /\bcountry\b|nation/],
  ["linkedin_url", /linkedin/],
  ["portfolio_url", /portfolio|personal website|website url/],
  ["github_url", /github/],
  ["current_job_title", /current (job )?title|job title|position title/],
  ["current_company", /current employer|current company/],
  ["total_years_experience", /years of experience|total experience/],
  ["work_authorization", /work authorization|authorized to work/],
  ["notice_period_days", /notice period/],
  ["expected_salary", /expected salary|desired salary|salary expectation/],
  ["summary", /professional summary|about you|bio/],
];

function setStatus(message, isError = false) {
  statusNode.textContent = message;
  statusNode.classList.toggle("error", isError);
}

function normalizeQuestion(question) {
  return question.toLocaleLowerCase().replace(/[^a-z0-9]+/g, " ").trim().replace(/\s+/g, " ");
}

function extensionMessage(message) {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendMessage(message, (response) => {
      if (chrome.runtime.lastError) return reject(new Error(chrome.runtime.lastError.message));
      if (!response?.ok) return reject(new Error(response?.error ?? "ApplyPilot could not complete this action."));
      resolve(response);
    });
  });
}

function loadProfile() {
  setStatus("Loading your saved profile…");
  chrome.runtime.sendMessage({ type: "APPLY_PILOT_LOAD_PROFILE" }, (response) => {
    if (chrome.runtime.lastError) {
      setStatus("Could not reach the ApplyPilot extension service. Reload the extension and try again.", true);
      return;
    }
    if (!response?.ok) {
      profileData = null;
      profileChipNode.hidden = true;
      setStatus(`${response?.error ?? "Could not load your profile."} Start the backend and check that your profile is set up.`, true);
      return;
    }
    profileData = response.data;
    const displayName = profileData.profile.full_name?.trim() || "Your saved profile";
    profileNameNode.textContent = displayName;
    profileInitialNode.textContent = displayName.charAt(0).toLocaleUpperCase();
    profileChipNode.hidden = false;
    renderAnswerHistory();
    setStatus(`Profile ready. Scan the application page when you’re ready.`);
  });
}

function activeTab() {
  return new Promise((resolve, reject) => {
    chrome.tabs.query({ active: true, lastFocusedWindow: true }, (tabs) => {
      if (chrome.runtime.lastError) return reject(new Error(chrome.runtime.lastError.message));
      if (!tabs[0]?.id) return reject(new Error("No active browser tab was found."));
      resolve(tabs[0]);
    });
  });
}

async function messagePage(message) {
  const tab = await activeTab();
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
  return new Promise((resolve, reject) => {
    chrome.tabs.sendMessage(tab.id, message, (response) => {
      if (chrome.runtime.lastError) return reject(new Error("This page does not allow form scanning. Open a regular job application page and try again."));
      if (!response?.ok) return reject(new Error("The application page did not respond."));
      resolve(response);
    });
  });
}

function resolveValue(field) {
  if (!profileData) return null;
  const label = `${field.label} ${field.name} ${field.autocomplete}`.toLowerCase();
  if (field.hasValue) return null;
  const savedAnswer = profileData.answers.find((item) =>
    normalizeQuestion(item.question) === normalizeQuestion(field.label)
  );
  if (savedAnswer) {
    return { value: savedAnswer.answer, source: "Remembered answer", answerId: savedAnswer.id };
  }
  if (field.sensitive) return null;
  const fullName = profileData.profile.full_name?.trim().split(/\s+/) ?? [];
  if (/\b(first|given) name\b/.test(label) && fullName.length) {
    return { value: fullName[0], source: "Profile: full name" };
  }
  if (/\b(last|family|sur)\s*name\b/.test(label) && fullName.length > 1) {
    return { value: fullName.slice(1).join(" "), source: "Profile: full name" };
  }
  for (const [key, pattern] of directRules) {
    if (pattern.test(label)) {
      const value = profileData.profile[key];
      if (value !== null && value !== undefined && String(value).trim()) {
        return { value: String(value), source: `Profile: ${key.replaceAll("_", " ")}` };
      }
    }
  }

  if (/skill|technology|technical stack/.test(label) && profileData.skills.length) {
    return { value: profileData.skills.map((skill) => skill.name).join(", "), source: "Verified skills" };
  }
  if (/resume|cv/.test(label) && /text|textarea/.test(field.type) && profileData.profile.summary) {
    return { value: profileData.profile.summary, source: "Profile summary" };
  }
  if (/company|employer/.test(label) && profileData.experiences[0]) {
    return { value: profileData.experiences[0].company_name, source: "Most recent experience" };
  }
  if (/school|university|college|institution/.test(label) && profileData.education[0]) {
    return { value: profileData.education[0].institution_name, source: "Most recent education" };
  }
  if (/degree|qualification/.test(label) && profileData.education[0]?.degree) {
    return { value: profileData.education[0].degree, source: "Most recent education" };
  }
  return null;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderAnswerHistory() {
  const answers = profileData?.answers ?? [];
  historyTitleNode.textContent = `Saved answer history (${answers.length})`;
  historyListNode.replaceChildren();
  if (!answers.length) {
    historyListNode.append(element("p", "muted", "Answers you choose to remember will appear here."));
    return;
  }
  for (const answer of answers) {
    const card = element("article", "memory-item");
    card.append(
      element("p", "memory-question", answer.question),
      element("p", "memory-answer", answer.answer),
      element("p", "memory-meta", `Used ${answer.use_count} times`),
    );
    const remove = element("button", "memory-delete", "Forget answer");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      remove.disabled = true;
      try {
        await extensionMessage({ type: "APPLY_PILOT_DELETE_ANSWER", answerId: answer.id });
        profileData.answers = profileData.answers.filter((item) => item.id !== answer.id);
        renderAnswerHistory();
        setStatus("Saved answer forgotten.");
      } catch (error) {
        remove.disabled = false;
        setStatus(error instanceof Error ? error.message : "Could not forget this answer.", true);
      }
    });
    card.append(remove);
    historyListNode.append(card);
  }
}

function renderSuggestions(fields) {
  suggestionsNode.replaceChildren();
  suggestions = fields.flatMap((field) => {
    const match = resolveValue(field);
    const looksLikeQuestion = field.required || field.type === "textarea" || /\?\s*$/.test(field.label) || /why|describe|explain|tell us|additional information/i.test(field.label);
    if (!match && !looksLikeQuestion) return [];
    return [{
      ...field,
      value: match?.value ?? "",
      source: match?.source ?? "New question — add an answer",
      answerId: match?.answerId ?? null,
      selected: Boolean(match?.value),
      remember: !match,
    }];
  });

  if (!suggestions.length) {
    suggestionsNode.append(element("div", "empty", "No confident matches found on this page. You can continue manually; ApplyPilot left uncertain fields untouched."));
    fillButton.disabled = true;
    return;
  }

  suggestions.forEach((suggestion, index) => {
    const card = element("div", "suggestion");
    const top = element("label", "suggestion-top");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = suggestion.selected;
    checkbox.addEventListener("change", () => { suggestions[index].selected = checkbox.checked; });
    top.append(checkbox, element("span", "field-label", suggestion.label + (suggestion.required ? " · required" : "")));
    card.append(top);

    let answer;
    if (suggestion.type === "select" || suggestion.type === "radio") {
      answer = document.createElement("select");
      answer.className = "answer";
      suggestion.options.forEach((option) => {
        const node = document.createElement("option");
        node.value = option.value;
        node.textContent = option.text;
        answer.append(node);
      });
      const exact = suggestion.options.find((option) => option.value.toLowerCase() === suggestion.value.toLowerCase() || option.text.toLowerCase() === suggestion.value.toLowerCase());
      if (exact) answer.value = exact.value;
      else {
        const option = document.createElement("option");
        option.value = suggestion.value;
        option.textContent = `Use: ${suggestion.value}`;
        answer.prepend(option);
        answer.value = suggestion.value;
      }
    } else {
      answer = suggestion.type === "textarea" ? document.createElement("textarea") : document.createElement("input");
      answer.className = "answer";
      if (answer instanceof HTMLInputElement) answer.type = "text";
      answer.value = suggestion.value;
    }
    const updateAnswer = () => {
      suggestions[index].value = answer.value;
      if (answer.value.trim()) {
        suggestions[index].selected = true;
        checkbox.checked = true;
      }
    };
    answer.addEventListener("input", updateAnswer);
    answer.addEventListener("change", updateAnswer);
    const rememberLabel = element("label", "remember-option");
    const rememberCheckbox = document.createElement("input");
    rememberCheckbox.type = "checkbox";
    rememberCheckbox.checked = suggestion.remember;
    rememberCheckbox.addEventListener("change", () => { suggestions[index].remember = rememberCheckbox.checked; });
    rememberLabel.append(rememberCheckbox, element("span", "remember-text", "Remember this answer next time"));
    card.append(answer, element("p", "match-note", suggestion.source), rememberLabel);
    suggestionsNode.append(card);
  });
  fillButton.disabled = false;
}

document.querySelector("#scan").addEventListener("click", async () => {
  if (!profileData) return setStatus("Load your profile first.", true);
  setStatus("Scanning the current page…");
  try {
    const result = await messagePage({ type: "APPLY_PILOT_SCAN_FORM" });
    formInfoNode.hidden = false;
    formInfoNode.textContent = `${result.title} · ${result.fields.length} fields found`;
    renderSuggestions(result.fields);
    setStatus(`Found ${result.fields.length} fillable fields and ${suggestions.length} confident profile matches.`);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : "Could not scan this page.", true);
  }
});

fillButton.addEventListener("click", async () => {
  const fields = suggestions.filter((item) => item.selected && item.value.trim());
  if (!fields.length) return setStatus("Select at least one field to fill.", true);
  setStatus("Filling the selected fields…");
  try {
    for (const field of fields) {
      if (!field.remember) continue;
      const response = await extensionMessage({
        type: "APPLY_PILOT_REMEMBER_ANSWER",
        answer: { question: field.label, answer: field.value },
      });
      field.answerId = response.answer.id;
      const previousIndex = profileData.answers.findIndex((item) => normalizeQuestion(item.question) === normalizeQuestion(response.answer.question));
      if (previousIndex >= 0) profileData.answers.splice(previousIndex, 1);
      profileData.answers.unshift(response.answer);
      renderAnswerHistory();
    }
    const result = await messagePage({ type: "APPLY_PILOT_FILL_FIELDS", fields });
    for (const field of fields) {
      if (field.answerId) {
        const response = await extensionMessage({ type: "APPLY_PILOT_RECORD_ANSWER_USE", answerId: field.answerId });
        const memoryIndex = profileData.answers.findIndex((item) => item.id === response.answer.id);
        if (memoryIndex >= 0) profileData.answers[memoryIndex] = response.answer;
      }
    }
    renderAnswerHistory();
    setStatus(`Filled ${result.filled} fields. Review the application before continuing.`);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : "Could not fill the page.", true);
  }
});

document.querySelector("#reload").addEventListener("click", loadProfile);
loadProfile();
