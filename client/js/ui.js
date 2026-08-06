/**
 * Small rendering helpers shared by every view.
 *
 * Developed by: Manisha Gaire
 */

/** Escape text before it goes into innerHTML. Every value the server sends
 *  passes through here — patient symptoms and names are user-supplied, so
 *  interpolating them raw would be an XSS hole. */
export function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

export const el = (id) => document.getElementById(id);

export function badge(status) {
  const key = String(status || "").toLowerCase();
  return `<span class="badge badge-${esc(key)}">${esc(status)}</span>`;
}

export function money(value) {
  const n = Number(value ?? 0);
  return n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function dateTime(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString(undefined, {
    year: "numeric", month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

export function dateOnly(value) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric", month: "short", day: "numeric",
  });
}

export function table(columns, rows, renderRow) {
  if (!rows.length) {
    return `<div class="empty">Nothing to show yet.</div>`;
  }
  return `
    <div class="table-wrap">
      <table>
        <thead><tr>${columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(renderRow).join("")}</tbody>
      </table>
    </div>`;
}

export function alert(kind, message) {
  return `<div class="alert alert-${kind}">${esc(message)}</div>`;
}

/** Confirm-then-run wrapper so destructive buttons always ask first. */
export async function confirmed(message, fn) {
  if (!window.confirm(message)) return false;
  await fn();
  return true;
}

let toastTimer;
export function toast(message, kind = "success") {
  let node = el("toast");
  if (!node) {
    node = document.createElement("div");
    node.id = "toast";
    node.style.cssText =
      "position:fixed;bottom:22px;right:22px;z-index:200;max-width:340px;";
    document.body.appendChild(node);
  }
  node.innerHTML = `<div class="alert alert-${kind}" style="box-shadow:var(--shadow-lg)">${esc(message)}</div>`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (node.innerHTML = ""), 4000);
}

/** Render a modal and resolve with the submitted form values, or null. */
export function modal({ title, fields, submitLabel = "Save" }) {
  return new Promise((resolve) => {
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML = `
      <div class="modal">
        <h3>${esc(title)}</h3>
        <form id="modal-form">
          ${fields
            .map(
              (f) => `
            <div class="field">
              <label for="m-${esc(f.name)}">${esc(f.label)}</label>
              ${
                f.type === "select"
                  ? `<select id="m-${esc(f.name)}" name="${esc(f.name)}">
                       ${f.options.map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join("")}
                     </select>`
                  : f.type === "textarea"
                    ? `<textarea id="m-${esc(f.name)}" name="${esc(f.name)}">${esc(f.value ?? "")}</textarea>`
                    : `<input id="m-${esc(f.name)}" name="${esc(f.name)}" type="${esc(f.type || "text")}"
                         value="${esc(f.value ?? "")}" ${f.step ? `step="${esc(f.step)}"` : ""}
                         ${f.min !== undefined ? `min="${esc(f.min)}"` : ""} ${f.required ? "required" : ""} />`
              }
            </div>`
            )
            .join("")}
          <div id="modal-error"></div>
          <div class="btn-row" style="margin-top:18px;justify-content:flex-end">
            <button type="button" class="btn btn-outline" id="modal-cancel">Cancel</button>
            <button type="submit" class="btn">${esc(submitLabel)}</button>
          </div>
        </form>
      </div>`;

    const close = (result) => {
      backdrop.remove();
      resolve(result);
    };

    backdrop.querySelector("#modal-cancel").onclick = () => close(null);
    backdrop.onclick = (e) => e.target === backdrop && close(null);
    backdrop.querySelector("#modal-form").onsubmit = (e) => {
      e.preventDefault();
      close(Object.fromEntries(new FormData(e.target)));
    };

    document.body.appendChild(backdrop);
    backdrop.querySelector("input,select,textarea")?.focus();
  });
}
