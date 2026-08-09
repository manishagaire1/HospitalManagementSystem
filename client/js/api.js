/**
 * HTTP client for the MediCare API.
 *
 * Developed by: Manisha Gaire
 *
 * This module is the entire contract between client and server. Nothing else
 * in the client knows a URL or a header — everything goes through here, so the
 * network boundary stays visible in one file.
 */

const API_BASE = window.MEDICARE_API_BASE || "http://127.0.0.1:8000/api";

const TOKEN_KEY = "medicare.access";
const REFRESH_KEY = "medicare.refresh";
const USER_KEY = "medicare.user";

export const tokens = {
  get access() {
    return localStorage.getItem(TOKEN_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  get user() {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY));
    } catch {
      return null;
    }
  },
  save({ access, refresh, user }) {
    if (access) localStorage.setItem(TOKEN_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    [TOKEN_KEY, REFRESH_KEY, USER_KEY].forEach((k) => localStorage.removeItem(k));
  },
};

/** Error carrying the server's field-level messages so forms can display them. */
export class ApiError extends Error {
  constructor(status, payload) {
    super(ApiError.summarise(status, payload));
    this.status = status;
    this.payload = payload ?? {};
  }

  static summarise(status, payload) {
    if (!payload) return `Request failed (${status})`;
    if (typeof payload === "string") return payload;
    if (payload.detail) return payload.detail;
    const first = Object.entries(payload)[0];
    if (!first) return `Request failed (${status})`;
    const [field, messages] = first;
    const text = Array.isArray(messages) ? messages[0] : messages;
    return field === "non_field_errors" ? text : `${field}: ${text}`;
  }

  /** Field errors keyed by field name, for inline form display. */
  get fields() {
    const out = {};
    for (const [key, value] of Object.entries(this.payload)) {
      if (key === "detail") continue;
      out[key] = Array.isArray(value) ? value[0] : String(value);
    }
    return out;
  }
}

/**
 * Exchange the refresh token for a new access token.
 *
 * Kept as a module-level promise so that if several requests expire at once,
 * they all await one refresh call rather than each firing their own and
 * invalidating each other's rotated token.
 */
let refreshInFlight = null;

async function refreshAccessToken() {
  if (!tokens.refresh) return null;
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: tokens.refresh }),
      });
      if (!res.ok) {
        tokens.clear();
        return null;
      }
      const data = await res.json();
      tokens.save(data);
      return data.access;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

async function request(path, { method = "GET", body, auth = true, raw = false } = {}) {
  const send = async (token) => {
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (auth && token) headers["Authorization"] = `Bearer ${token}`;

    return fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  };

  let res = await send(tokens.access);

  // One transparent retry after refreshing an expired access token.
  if (res.status === 401 && auth && tokens.refresh) {
    const fresh = await refreshAccessToken();
    if (fresh) res = await send(fresh);
  }

  if (raw) {
    if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
    return res.blob();
  }

  if (res.status === 204) return null;

  const payload = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, payload);
  return payload;
}

/** Collapse DRF's paginated envelope so callers always get a plain array. */
const listOf = (payload) => (Array.isArray(payload) ? payload : payload?.results ?? []);

export const api = {
  // --- auth ---
  register: (data) => request("/auth/register/", { method: "POST", body: data, auth: false }),
  login: async (username, password) => {
    const data = await request("/auth/login/", {
      method: "POST",
      body: { username, password },
      auth: false,
    });
    tokens.save(data);
    return data;
  },
  logout: () => tokens.clear(),
  me: () => request("/auth/me/"),
  changePassword: (data) => request("/auth/change-password/", { method: "POST", body: data }),

  // --- dashboard ---
  adminDashboard: () => request("/dashboard/admin/"),

  // --- doctors ---
  listDoctors: async (params = "") => listOf(await request(`/doctors/${params}`)),
  departments: () => request("/doctors/departments/"),
  approveDoctor: (id) => request(`/doctors/${id}/approve/`, { method: "POST" }),
  rejectDoctor: (id) => request(`/doctors/${id}/reject/`, { method: "POST" }),
  updateDoctor: (id, data) => request(`/doctors/${id}/`, { method: "PATCH", body: data }),

  // --- schedules ---
  myDoctorProfile: () => request("/doctors/me/"),
  availability: (doctorId) => request(`/doctors/${doctorId}/availability/`),
  addAvailability: (doctorId, data) =>
    request(`/doctors/${doctorId}/availability/`, { method: "POST", body: data }),
  removeAvailability: (doctorId, windowId) =>
    request(`/doctors/${doctorId}/availability/${windowId}/`, { method: "DELETE" }),
  slots: (doctorId, date) => request(`/doctors/${doctorId}/slots/?date=${date}`),

  // --- patients ---
  listPatients: async (params = "") => listOf(await request(`/patients/${params}`)),
  myPatientProfile: () => request("/patients/me/"),
  approvePatient: (id) => request(`/patients/${id}/approve/`, { method: "POST" }),
  rejectPatient: (id) => request(`/patients/${id}/reject/`, { method: "POST" }),
  updatePatient: (id, data) => request(`/patients/${id}/`, { method: "PATCH", body: data }),
  dischargePatient: (id, charges) =>
    request(`/patients/${id}/discharge/`, { method: "POST", body: charges }),

  // --- appointments ---
  listAppointments: async (params = "") => listOf(await request(`/appointments/${params}`)),
  bookAppointment: (data) => request("/appointments/", { method: "POST", body: data }),
  approveAppointment: (id) => request(`/appointments/${id}/approve/`, { method: "POST" }),
  rejectAppointment: (id) => request(`/appointments/${id}/reject/`, { method: "POST" }),
  completeAppointment: (id) => request(`/appointments/${id}/complete/`, { method: "POST" }),
  cancelAppointment: (id) => request(`/appointments/${id}/cancel/`, { method: "POST" }),

  // --- medical records ---
  listRecords: async (params = "") => listOf(await request(`/records/${params}`)),
  createRecord: (data) => request("/records/", { method: "POST", body: data }),
  updateRecord: (id, data) => request(`/records/${id}/`, { method: "PATCH", body: data }),

  // --- billing ---
  listDischarges: async (params = "") => listOf(await request(`/discharges/${params}`)),
  invoicePdf: (id) => request(`/invoices/${id}/pdf/`, { raw: true }),
};

export { API_BASE };
