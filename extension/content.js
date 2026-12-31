(() => {
if (globalThis.__APPLY_PILOT_CONTENT_INSTALLED__) return;
globalThis.__APPLY_PILOT_CONTENT_INSTALLED__ = true;

const APPLY_PILOT_SCAN = "APPLY_PILOT_SCAN_FORM";
const APPLY_PILOT_FILL = "APPLY_PILOT_FILL_FIELDS";

function fieldLabel(element) {
  const explicit = element.labels ? [...element.labels].map((label) => label.innerText).join(" ") : "";
  const container = element.closest("label")?.innerText ?? "";
  const describedBy = (element.getAttribute("aria-describedby") ?? "")
    .split(/\s+/)
    .map((id) => document.getElementById(id)?.innerText ?? "")
    .join(" ");
  return [
    explicit,
    container,
    element.getAttribute("aria-label"),
    element.getAttribute("placeholder"),
    element.getAttribute("name"),
    element.id,
    describedBy,
  ]
    .filter(Boolean)
    .join(" ")
    .replace(/\s+/g, " ")
    .trim();
}

function scanForm() {
  const sensitive = /\b(gender|race|ethnic|disab|veteran|birth|age|social security|ssn|criminal|conviction|password|visa status)\b/i;
  const elements = [...document.querySelectorAll("input, textarea, select")];
  return elements.flatMap((element, index) => {
    const type = (element.getAttribute("type") ?? "text").toLowerCase();
    if (["hidden", "submit", "button", "reset", "image", "password", "file", "checkbox", "radio"].includes(type)) return [];
    if (element.disabled || element.readOnly || element.getAttribute("aria-hidden") === "true") return [];
    const label = fieldLabel(element);
    if (!label || sensitive.test(label)) return [];
    const options = element instanceof HTMLSelectElement
      ? [...element.options].map((option) => ({ value: option.value, text: option.text.trim() })).filter((option) => option.text)
      : [];
    return [{
      index,
      label,
      name: element.getAttribute("name") ?? "",
      type: element instanceof HTMLSelectElement ? "select" : element instanceof HTMLTextAreaElement ? "textarea" : type,
      autocomplete: element.getAttribute("autocomplete") ?? "",
      required: element.required || element.getAttribute("aria-required") === "true",
      value: element.value ?? "",
      options,
    }];
  });
}

function setNativeValue(element, value) {
  const prototype = element instanceof HTMLTextAreaElement
    ? HTMLTextAreaElement.prototype
    : element instanceof HTMLSelectElement
      ? HTMLSelectElement.prototype
      : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(prototype, "value")?.set;
  if (setter) setter.call(element, value);
  else element.value = value;
  element.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: value }));
  element.dispatchEvent(new Event("change", { bubbles: true }));
}

function fillFields(fields) {
  const elements = [...document.querySelectorAll("input, textarea, select")];
  let filled = 0;
  for (const field of fields) {
    const element = elements[field.index];
    if (!element || element.disabled || element.readOnly || !field.value) continue;
    if (element instanceof HTMLSelectElement) {
      const option = [...element.options].find((candidate) =>
        candidate.value.toLowerCase() === field.value.toLowerCase() ||
        candidate.text.trim().toLowerCase() === field.value.trim().toLowerCase()
      );
      if (!option) continue;
      setNativeValue(element, option.value);
    } else {
      setNativeValue(element, field.value);
    }
    filled += 1;
  }
  return filled;
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === APPLY_PILOT_SCAN) {
    sendResponse({ ok: true, fields: scanForm(), title: document.title, url: location.href });
    return false;
  }
  if (message?.type === APPLY_PILOT_FILL) {
    sendResponse({ ok: true, filled: fillFields(message.fields ?? []) });
    return false;
  }
  return false;
});
})();
