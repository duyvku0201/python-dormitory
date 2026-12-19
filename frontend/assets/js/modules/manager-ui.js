import { element, failureMessage, feedback } from "./student-ui.js";

export function makeForm(fields, buttonText, submit, context, action) {
  const form = element("form");
  if (action) form.dataset.action = action;
  for (const field of fields) {
    const wrapper = element("div", undefined, "form-field");
    const label = element("label", field.label);
    const input = element(field.choices ? "select" : field.type === "textarea" ? "textarea" : "input");
    const id = `field-${crypto.randomUUID()}`;
    label.htmlFor = id;
    input.id = id;
    input.name = field.name;
    input.required = field.required !== false;
    if (field.choices) {
      for (const [value, text] of field.choices) {
        const option = element("option", text);
        option.value = value;
        input.append(option);
      }
    } else if (field.type !== "textarea") {
      input.type = field.type || "text";
      if (field.type === "number") input.step = field.step || "any";
    }
    if (field.value !== undefined && field.value !== null) input.value = String(field.value);
    wrapper.append(label, input);
    form.append(wrapper);
  }
  const button = element("button", buttonText, "button");
  button.type = "submit";
  const result = feedback();
  form.append(button, result.status, result.error);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    result.error.textContent = "";
    result.status.textContent = "";
    button.disabled = true;
    try {
      await submit(Object.fromEntries(new FormData(form)));
    } catch (error) {
      showError(result.error, error, context);
    } finally {
      button.disabled = false;
    }
  });
  return form;
}

export function showError(container, error, context) {
  container.textContent = failureMessage(error);
  if (error.status === 409 && context.reload) {
    const reload = element("button", "Tải lại dữ liệu", "button");
    reload.type = "button";
    reload.addEventListener("click", () => context.reload());
    container.append(" ", reload);
  }
}

export function actionButton(text, action, context, actionName) {
  const wrapper = element("div");
  const button = element("button", text, "button");
  if (actionName) button.dataset.action = actionName;
  button.type = "button";
  const result = feedback();
  wrapper.append(button, result.status, result.error);
  button.addEventListener("click", async () => {
    button.disabled = true;
    result.error.textContent = "";
    try {
      await action();
    } catch (error) {
      showError(result.error, error, context);
    } finally {
      button.disabled = false;
    }
  });
  return wrapper;
}

export function reasonFor(context, message) {
  const reason = context.prompt(message);
  if (reason === null) return null;
  if (!reason.trim()) throw new Error("Vui lòng nhập lý do.");
  return reason.trim();
}

export function optional(value) {
  return value.trim() || null;
}
