"use strict";

const $ = (s) => document.querySelector(s);
let slots = [];

async function loadSlots() {
  const res = await fetch("/api/slots", { credentials: "same-origin" });
  const data = await res.json();
  slots = data.slots;
  const sel = $("#slot-select");
  const prev = sel.value;
  sel.replaceChildren();
  for (const s of slots) {
    const o = document.createElement("option");
    o.value = String(s.id);
    o.textContent = s.title + " · " + s.datetime;
    sel.append(o);
  }
  if (prev && slots.some((s) => String(s.id) === prev)) sel.value = prev;
  await loadBookings();
}

async function loadBookings() {
  const sel = $("#slot-select");
  const id = sel.value;
  if (!id) return;
  const slot = slots.find((s) => String(s.id) === id);
  $("#slot-info").textContent = slot
    ? "Мест: занято " + slot.taken + " из " + slot.capacity + " · свободно " + slot.left
    : "";

  const res = await fetch("/api/slots/" + id + "/bookings", { credentials: "same-origin" });
  const data = await res.json();
  const rows = $("#rows");
  rows.replaceChildren();
  for (const b of data.bookings) {
    const tr = document.createElement("tr");
    const cells = [b.id, b.name, b.contact, b.created_at.replace("T", " ").replace("+00:00", " UTC")];
    for (const c of cells) {
      const td = document.createElement("td");
      td.textContent = c;
      tr.append(td);
    }
    rows.append(tr);
  }
  $("#empty").hidden = data.bookings.length > 0;
}

$("#slot-select").addEventListener("change", loadBookings);
$("#refresh").addEventListener("click", loadSlots);
loadSlots().catch(() => {
  $("#slot-info").textContent = "Нет связи с сервисом. Проверьте, что сервер запущен.";
});
