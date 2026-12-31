(() => {
if (globalThis.__APPLY_PILOT_CONTENT_INSTALLED__) return;
globalThis.__APPLY_PILOT_CONTENT_INSTALLED__ = true;

const APPLY_PILOT_SCAN = "APPLY_PILOT_SCAN_FORM";
const APPLY_PILOT_FILL = "APPLY_PILOT_FILL_FIELDS";

function fieldLabel(element) {
  const legend = element.closest("fieldset")?.querySelector("legend")?.innerText ?? "";
  const explicit = element.labels ? [...element.labels].map((label) => label.innerText).join(" ") : "";
  const container = element.closest("label")?.innerText ?? "";
  const describedBy = (element.getAttribute("aria-describedby") ?? "")
    .split(/\s+/)
    .map((id) => document.getElementById(id)?.innerText ?? "")
    .join(" ");
  const visible = [
    explicit,
    container,
    element.getAttribute("aria-label"),
    element.getAttribute("placeholder"),
    describedBy,
    legend,
  ]
    .filter(Boolean)
    .filter((value, index, values) => values.findIndex((other) => other.trim().toLowerCase() === value.trim().toLowerCase()) === index)
    .join(" ")
    .replace(/\s+/g, " ")
    .trim();
  return visible || [element.getAttribute("name"), element.id].filter(Boolean).join(" ").trim();
}

function scanForm() {
  const sensitive = /\b(gender|race|ethnic|disab|veteran|birth|age|social security|ssn|criminal|conviction|password|visa status)\b/i;
  const elements = [...document.querySelectorAll("input, textarea, select")];
  const seenRadioGroups = new Set();
  return elements.flatMap((element, index) => {
    const type = (element.getAttribute("type") ?? "text").toLowerCase();
    if (["hidden", "submit", "button", "reset", "image", "password", "file", "checkbox"].includes(type)) return [];
    if (element.disabled || element.readOnly || element.getAttribute("aria-hidden") === "true") return [];
    if (type === "radio") {
      const name = element.getAttribute("name") ?? "";
      if (!name || seenRadioGroups.has(name)) return [];
      seenRadioGroups.add(name);
      const group = elements.filter((candidate) =>
        candidate instanceof HTMLInputElement && candidate.type === "radio" && candidate.name === name
      );
      const legend = element.closest("fieldset")?.querySelector("legend")?.innerText?.trim();
      const options = group.map((option) => ({ value: option.value, text: option.labels?.[0]?.innerText?.trim() || option.value }));
      return [{
        index,
        label: legend || fieldLabel(element),
        name,
        type: "radio",
        autocomplete: "",
        required: group.some((option) => option.required || option.getAttribute("aria-required") === "true"),
        hasValue: group.some((option) => option.checked),
        sensitive: sensitive.test(legend || fieldLabel(element)),
        options,
      }];
    }
    const label = fieldLabel(element);
    if (!label) return [];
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
      hasValue: Boolean(element.value),
      sensitive: sensitive.test(label),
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
    if (field.type === "radio") {
      const group = elements.filter((candidate) =>
        candidate instanceof HTMLInputElement && candidate.type === "radio" && candidate.name === field.name
      );
      const option = group.find((candidate) =>
        candidate.value.toLowerCase() === field.value.toLowerCase() ||
        candidate.labels?.[0]?.innerText?.trim().toLowerCase() === field.value.trim().toLowerCase()
      );
      if (!option) continue;
      option.checked = true;
      option.dispatchEvent(new Event("input", { bubbles: true }));
      option.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (element instanceof HTMLSelectElement) {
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
