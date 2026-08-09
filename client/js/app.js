/**
 * Application shell: authentication screens, routing and navigation.
 *
 * Developed by: Manisha Gaire
 */

import { api, API_BASE, ApiError, tokens } from "./api.js";
import { alert, esc, toast } from "./ui.js";
import * as views from "./views.js";

const app = document.getElementById("app");

/** Routes available to each role. The server enforces these boundaries too —
 *  this map only decides what the navigation offers. */
const ROUTES = {
  ADMIN: [
    { path: "dashboard", label: "Dashboard", view: views.adminDashboard },
    { path: "doctors", label: "Doctors", view: views.adminDoctors },
    { path: "patients", label: "Patients", view: views.adminPatients },
    { path: "appointments", label: "Appointments", view: views.adminAppointments },
    { path: "invoices", label: "Invoices", view: views.adminInvoices },
  ],
  DOCTOR: [
    { path: "dashboard", label: "Dashboard", view: views.doctorDashboard },
    { path: "appointments", label: "Appointments", view: views.doctorAppointments },
    { path: "patients", label: "My patients", view: views.doctorPatients },
    { path: "records", label: "Consultation records", view: views.doctorRecords },
    { path: "availability", label: "Availability", view: views.doctorAvailability },
  ],
  PATIENT: [
    { path: "dashboard", label: "Dashboard", view: views.patientDashboard },
    { path: "doctors", label: "Find a doctor", view: views.patientDoctors },
    { path: "appointments", label: "My appointments", view: views.patientAppointments },
    { path: "records", label: "Medical history", view: views.patientRecords },
    { path: "invoices", label: "My invoices", view: views.patientInvoices },
  ],
};

const brandMark = `<div class="brand-mark">✚</div>`;

/* ----------------------------------------------------------------- auth --- */

function renderLogin(prefill = {}) {
  app.innerHTML = `
    <div class="auth-wrap">
      <div class="auth-card">
        <div class="auth-brand">
          ${brandMark}
          <h1>MediCare</h1>
          <p>Hospital Management System</p>
        </div>
        <div id="login-alert"></div>
        <form id="login-form">
          <div class="field">
            <label for="username">Username</label>
            <input id="username" name="username" required autocomplete="username" value="${esc(prefill.username ?? "")}" />
          </div>
          <div class="field">
            <label for="password">Password</label>
            <input id="password" name="password" type="password" required autocomplete="current-password" />
          </div>
          <button type="submit" class="btn" style="width:100%;justify-content:center">Sign in</button>
        </form>
        <div class="auth-switch">No account? <a href="#/register">Register here</a></div>
      </div>
    </div>`;

  document.getElementById("login-form").onsubmit = async (e) => {
    e.preventDefault();
    const button = e.target.querySelector("button");
    const alertBox = document.getElementById("login-alert");
    button.disabled = true;
    alertBox.innerHTML = "";

    const form = Object.fromEntries(new FormData(e.target));
    try {
      await api.login(form.username, form.password);
      location.hash = "#/dashboard";
      route();
    } catch (err) {
      const message =
        err instanceof ApiError && err.status === 401
          ? "Incorrect username or password."
          : err.message;
      alertBox.innerHTML = alert("error", message);
    } finally {
      button.disabled = false;
    }
  };
}

function renderRegister() {
  app.innerHTML = `
    <div class="auth-wrap">
      <div class="auth-card">
        <div class="auth-brand">
          ${brandMark}
          <h1>Create an account</h1>
          <p>Register as a patient or a doctor</p>
        </div>
        <div class="role-tabs" id="role-tabs">
          <button type="button" data-role="PATIENT" class="active">Patient</button>
          <button type="button" data-role="DOCTOR">Doctor</button>
        </div>
        <div id="register-alert"></div>
        <form id="register-form">
          <input type="hidden" name="role" id="role" value="PATIENT" />
          <div class="field-row">
            <div class="field"><label for="first_name">First name</label><input id="first_name" name="first_name" required /></div>
            <div class="field"><label for="last_name">Last name</label><input id="last_name" name="last_name" required /></div>
          </div>
          <div class="field"><label for="username">Username</label><input id="username" name="username" required autocomplete="username" /></div>
          <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" required autocomplete="email" /></div>
          <div class="field-row">
            <div class="field"><label for="mobile">Mobile</label><input id="mobile" name="mobile" /></div>
            <div class="field"><label for="address">Address</label><input id="address" name="address" /></div>
          </div>
          <div class="field" id="patient-fields">
            <label for="symptoms">Symptoms</label>
            <textarea id="symptoms" name="symptoms" placeholder="Describe what brings you in"></textarea>
          </div>
          <div class="field" id="doctor-fields" style="display:none">
            <label for="department">Department</label>
            <select id="department" name="department"></select>
          </div>
          <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" required autocomplete="new-password" /></div>
          <div class="field"><label for="password_confirm">Confirm password</label><input id="password_confirm" name="password_confirm" type="password" required autocomplete="new-password" /></div>
          <button type="submit" class="btn" style="width:100%;justify-content:center">Create account</button>
        </form>
        <div class="auth-switch">Already registered? <a href="#/login">Sign in</a></div>
      </div>
    </div>`;

  // Departments come from the server so the client never hardcodes the list.
  fetchDepartments();

  const tabs = document.getElementById("role-tabs");
  tabs.onclick = (e) => {
    const button = e.target.closest("[data-role]");
    if (!button) return;
    tabs.querySelectorAll("button").forEach((b) => b.classList.remove("active"));
    button.classList.add("active");

    const role = button.dataset.role;
    document.getElementById("role").value = role;
    document.getElementById("patient-fields").style.display = role === "PATIENT" ? "" : "none";
    document.getElementById("doctor-fields").style.display = role === "DOCTOR" ? "" : "none";
  };

  document.getElementById("register-form").onsubmit = async (e) => {
    e.preventDefault();
    const button = e.target.querySelector("button[type=submit]");
    const alertBox = document.getElementById("register-alert");
    button.disabled = true;
    alertBox.innerHTML = "";

    const form = Object.fromEntries(new FormData(e.target));
    try {
      const result = await api.register(form);
      renderLogin({ username: form.username });
      document.getElementById("login-alert").innerHTML = alert("success", result.detail);
    } catch (err) {
      alertBox.innerHTML = alert("error", err.message);
      button.disabled = false;
    }
  };
}

async function fetchDepartments() {
  const select = document.getElementById("department");
  if (!select) return;
  try {
    // The endpoint sits behind auth and registration happens signed-out, so
    // fall back to the static list when it answers 401.
    const res = await fetch(`${API_BASE}/doctors/departments/`);
    const options = res.ok
      ? await res.json()
      : [
          { value: "CARDIOLOGY", label: "Cardiologist" },
          { value: "DERMATOLOGY", label: "Dermatologist" },
          { value: "EMERGENCY", label: "Emergency Medicine Specialist" },
          { value: "IMMUNOLOGY", label: "Allergist / Immunologist" },
          { value: "ANESTHESIOLOGY", label: "Anesthesiologist" },
          { value: "SURGERY", label: "Colon and Rectal Surgeon" },
          { value: "NEUROLOGY", label: "Neurologist" },
          { value: "PEDIATRICS", label: "Pediatrician" },
        ];
    select.innerHTML = options
      .map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`)
      .join("");
  } catch {
    select.innerHTML = `<option value="CARDIOLOGY">Cardiologist</option>`;
  }
}

function renderPendingApproval(user) {
  app.innerHTML = `
    <div class="auth-wrap">
      <div class="auth-card" style="text-align:center">
        <div class="auth-brand">${brandMark}<h1>Awaiting approval</h1></div>
        <p style="color:var(--slate-500);font-size:14px;margin-bottom:20px">
          Thanks for registering, ${esc(user.first_name || user.username)}. An administrator
          needs to approve your ${esc(user.role.toLowerCase())} account before you can use the system.
        </p>
        <button class="btn btn-outline" id="recheck">Check again</button>
        <button class="btn btn-outline" id="signout" style="margin-left:8px">Sign out</button>
      </div>
    </div>`;

  document.getElementById("recheck").onclick = route;
  document.getElementById("signout").onclick = () => {
    api.logout();
    location.hash = "#/login";
    route();
  };
}

/* --------------------------------------------------------------- shell --- */

function renderShell(user, routes, active) {
  app.innerHTML = `
    <div class="topbar">
      <a class="brand" href="#/dashboard">${brandMark} MediCare</a>
      <div class="topbar-right">
        <div class="user-chip">
          <strong>${esc(user.full_name || user.username)}</strong>
          ${esc(user.role.charAt(0) + user.role.slice(1).toLowerCase())}
        </div>
        <button class="btn btn-outline btn-sm" id="signout">Sign out</button>
      </div>
    </div>
    <div class="shell">
      <nav class="sidebar">
        <div class="sidebar-label">Menu</div>
        ${routes
          .map((r) => `<a href="#/${r.path}" class="${r.path === active ? "active" : ""}">${esc(r.label)}</a>`)
          .join("")}
      </nav>
      <main id="view"><div class="loading">Loading…</div></main>
    </div>`;

  document.getElementById("signout").onclick = () => {
    api.logout();
    location.hash = "#/login";
    route();
  };
}

/* -------------------------------------------------------------- routing --- */

async function route() {
  const hash = (location.hash || "#/login").replace(/^#\//, "");

  if (!tokens.access) {
    return hash === "register" ? renderRegister() : renderLogin();
  }

  // A signed-in user has no business on the login or register screens.
  if (hash === "login" || hash === "register") {
    location.hash = "#/dashboard";
    return;
  }

  let user;
  try {
    user = await api.me();
  } catch {
    api.logout();
    return renderLogin();
  }

  if (!user.is_approved) return renderPendingApproval(user);

  const routes = ROUTES[user.role] ?? ROUTES.PATIENT;
  const match = routes.find((r) => r.path === hash) ?? routes[0];

  renderShell(user, routes, match.path);
  const viewRoot = document.getElementById("view");

  try {
    const result = await match.view();
    viewRoot.innerHTML = result.html;
    result.bind?.(viewRoot, route);
  } catch (err) {
    viewRoot.innerHTML = alert("error", err.message || "Could not load this page.");
    if (!(err instanceof ApiError)) throw err;
  }
}

window.addEventListener("hashchange", route);
window.addEventListener("DOMContentLoaded", route);

// Surface unexpected failures instead of letting them die in the console.
window.addEventListener("unhandledrejection", (e) => {
  toast(e.reason?.message ?? "Something went wrong.", "error");
});

route();
