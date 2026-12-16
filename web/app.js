"use strict";

const $ = (s) => document.querySelector(s);

function clearErrors() {
  ["slot-error", "name-error", "contact-error"].forEach((id) => {
    document.getElementById(id).textContent = "";
  });
}

function slotLabel(s) {
  const left = s.left > 0 ? "свободно: " + s.left : "мест нет";
  return s.title + " · " + s.datetime + " · " + left;
}

async function loadSlots() {
  const box = $("#slot-list");
  const res = await fetch("/api/slots", { credentials: "same-origin" });
  const data = await res.json();
  box.replaceChildren();
  for (const s of data.slots) {
    const label = document.createElement("label");
    label.className = "slot-option" + (s.left === 0 ? " is-full" : "");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "slot";
    radio.value = String(s.id);
    radio.disabled = s.left === 0;
    const span = document.createElement("span");
    span.className = "slot-text";
    const strong = document.createElement("strong");
    strong.textContent = s.title;
    const meta = document.createElement("span");
    meta.className = "slot-meta";
    meta.textContent = s.datetime + " · " + (s.left > 0 ? "свободно: " + s.left : "мест нет");
    span.append(strong, document.createElement("br"), meta);
    label.append(radio, span);
    box.append(label);
  }
}

$("#book-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearErrors();
  const result = $("#result");
  result.hidden = true;
  result.className = "result";
  const checked = document.querySelector('input[name="slot"]:checked');
  const slotId = checked ? Number(checked.value) : null;
  const name = $("#name").value;
  const contact = $("#contact").value;

  const btn = $("#submit");
  btn.disabled = true;
  try {
    const res = await fetch("/api/bookings", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot_id: slotId, name: name, contact: contact }),
    });
    const data = await res.json();
    if (res.status === 201) {
      result.hidden = false;
      result.classList.add("ok");
      result.textContent = "Вы записаны: " + data.slot.title + " (" + data.slot.datetime + "). Имя: " + name.trim() + ".";
      $("#name").value = "";
      $("#contact").value = "";
      await loadSlots();
    } else if (res.status === 409) {
      $("#slot-error").textContent = data.error || "На это занятие места закончились.";
      await loadSlots();
    } else {
      if (data.field === "name") $("#name-error").textContent = data.error;
      else if (data.field === "contact") $("#contact-error").textContent = data.error;
      else if (data.field === "slot_id") $("#slot-error").textContent = data.error;
      else $("#slot-error").textContent = data.error || "Проверьте данные формы.";
    }
  } catch (err) {
    result.hidden = false;
    result.classList.add("err");
    result.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен, и повторите.";
  } finally {
    btn.disabled = false;
  }
});

["name", "contact"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => {
    document.getElementById(id + "-error").textContent = "";
  });
});

loadSlots().catch(() => {
  const r = $("#result");
  r.hidden = false;
  r.classList.add("err");
  r.textContent = "Нет связи с сервисом. Проверьте, что сервер запущен.";
});
