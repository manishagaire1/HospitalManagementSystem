/**
 * Screen renderers, one per route.
 *
 * Developed by: Manisha Gaire
 *
 * Each view fetches what it needs from the API and returns an HTML string.
 * Handlers are attached afterwards via `bind`, keeping markup and behaviour
 * separated without pulling in a framework.
 */

import { api, ApiError } from "./api.js";
import {
  alert, badge, confirmed, dateOnly, dateTime, esc, modal, money, table, toast,
} from "./ui.js";

/* ---------------------------------------------------------------- admin --- */

export async function adminDashboard() {
  const stats = await api.adminDashboard();
  const card = (label, value, hint) => `
    <div class="stat">
      <div class="stat-label">${esc(label)}</div>
      <div class="stat-value">${esc(value)}</div>
      ${hint ? `<div class="stat-hint">${esc(hint)}</div>` : ""}
    </div>`;

  return {
    html: `
      <h1 class="page-title">Dashboard</h1>
      <p class="page-sub">Overview of the hospital at a glance.</p>
      <div class="stat-grid">
        ${card("Doctors", stats.doctors.total, `${stats.doctors.pending} awaiting approval`)}
        ${card("Patients", stats.patients.total, `${stats.patients.pending} awaiting approval`)}
        ${card("Currently admitted", stats.patients.admitted, "Not yet discharged")}
        ${card("Appointments", stats.appointments.total, `${stats.appointments.pending} pending`)}
      </div>
      ${
        stats.doctors.pending + stats.patients.pending > 0
          ? alert("warning",
              `${stats.doctors.pending} doctor(s) and ${stats.patients.pending} patient(s) are waiting for approval.`)
          : ""
      }`,
  };
}

export async function adminDoctors() {
  const doctors = await api.listDoctors();
  return {
    html: `
      <h1 class="page-title">Doctors</h1>
      <p class="page-sub">Approve registrations and manage the medical staff.</p>
      <div class="card">
        ${table(
          ["Name", "Department", "Mobile", "Fee", "Patients", "Status", ""],
          doctors,
          (d) => `
            <tr>
              <td><strong>${esc(d.name)}</strong><br /><span style="color:var(--slate-500);font-size:12px">${esc(d.user?.email ?? "")}</span></td>
              <td>${esc(d.department_display)}</td>
              <td>${esc(d.mobile || "—")}</td>
              <td>${money(d.consultation_fee)}</td>
              <td>${esc(d.patient_count ?? 0)}</td>
              <td>${d.is_approved ? badge("Approved") : badge("Pending")}</td>
              <td>
                <div class="btn-row">
                  ${d.is_approved ? "" : `<button class="btn btn-sm" data-approve-doctor="${d.id}">Approve</button>`}
                  <button class="btn btn-sm btn-outline" data-edit-doctor="${d.id}" data-fee="${esc(d.consultation_fee)}">Fee</button>
                  <button class="btn btn-sm btn-danger" data-reject-doctor="${d.id}" data-name="${esc(d.name)}">Remove</button>
                </div>
              </td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-approve-doctor]").forEach((btn) => {
        btn.onclick = async () => {
          await api.approveDoctor(btn.dataset.approveDoctor);
          toast("Doctor approved.");
          rerender();
        };
      });
      root.querySelectorAll("[data-reject-doctor]").forEach((btn) => {
        btn.onclick = () =>
          confirmed(
            `Remove ${btn.dataset.name}? This deletes their account permanently.`,
            async () => {
              await api.rejectDoctor(btn.dataset.rejectDoctor);
              toast("Doctor removed.");
              rerender();
            }
          );
      });
      root.querySelectorAll("[data-edit-doctor]").forEach((btn) => {
        btn.onclick = async () => {
          const result = await modal({
            title: "Consultation fee",
            submitLabel: "Update",
            fields: [{ name: "consultation_fee", label: "Fee", type: "number", step: "0.01", min: 0, value: btn.dataset.fee }],
          });
          if (!result) return;
          await api.updateDoctor(btn.dataset.editDoctor, result);
          toast("Fee updated.");
          rerender();
        };
      });
    },
  };
}

export async function adminPatients() {
  const [patients, doctors] = await Promise.all([
    api.listPatients(),
    api.listDoctors("?approved=true"),
  ]);

  return {
    html: `
      <h1 class="page-title">Patients</h1>
      <p class="page-sub">Approve admissions, assign doctors and discharge patients.</p>
      <div class="card">
        ${table(
          ["Name", "Symptoms", "Doctor", "Admitted", "Days", "Status", ""],
          patients,
          (p) => `
            <tr>
              <td><strong>${esc(p.name)}</strong><br /><span style="color:var(--slate-500);font-size:12px">${esc(p.mobile || "")}</span></td>
              <td>${esc(p.symptoms)}</td>
              <td>${esc(p.assigned_doctor?.name ?? "Unassigned")}</td>
              <td>${dateOnly(p.admit_date)}</td>
              <td>${esc(p.days_admitted)}</td>
              <td>${p.is_discharged ? badge("Completed") : p.is_approved ? badge("Approved") : badge("Pending")}</td>
              <td>
                <div class="btn-row">
                  ${p.is_approved ? "" : `<button class="btn btn-sm" data-approve-patient="${p.id}">Approve</button>`}
                  <button class="btn btn-sm btn-outline" data-assign="${p.id}">Assign</button>
                  ${
                    p.is_approved && !p.is_discharged
                      ? `<button class="btn btn-sm btn-outline" data-discharge="${p.id}" data-name="${esc(p.name)}">Discharge</button>`
                      : ""
                  }
                  <button class="btn btn-sm btn-danger" data-reject-patient="${p.id}" data-name="${esc(p.name)}">Remove</button>
                </div>
              </td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-approve-patient]").forEach((btn) => {
        btn.onclick = async () => {
          await api.approvePatient(btn.dataset.approvePatient);
          toast("Patient approved.");
          rerender();
        };
      });
      root.querySelectorAll("[data-reject-patient]").forEach((btn) => {
        btn.onclick = () =>
          confirmed(`Remove ${btn.dataset.name}? This deletes their account permanently.`, async () => {
            await api.rejectPatient(btn.dataset.rejectPatient);
            toast("Patient removed.");
            rerender();
          });
      });
      root.querySelectorAll("[data-assign]").forEach((btn) => {
        btn.onclick = async () => {
          const result = await modal({
            title: "Assign a doctor",
            submitLabel: "Assign",
            fields: [{
              name: "assigned_doctor_id", label: "Doctor", type: "select",
              options: doctors.map((d) => ({ value: d.id, label: `${d.name} — ${d.department_display}` })),
            }],
          });
          if (!result) return;
          await api.updatePatient(btn.dataset.assign, result);
          toast("Doctor assigned.");
          rerender();
        };
      });
      root.querySelectorAll("[data-discharge]").forEach((btn) => {
        btn.onclick = async () => {
          const result = await modal({
            title: `Discharge ${btn.dataset.name}`,
            submitLabel: "Discharge and invoice",
            fields: [
              { name: "room_charge_per_day", label: "Room charge per day", type: "number", step: "0.01", min: 0, value: "0", required: true },
              { name: "medicine_cost", label: "Medicine cost", type: "number", step: "0.01", min: 0, value: "0" },
              { name: "doctor_fee", label: "Doctor fee", type: "number", step: "0.01", min: 0, value: "0" },
              { name: "other_charge", label: "Other charges", type: "number", step: "0.01", min: 0, value: "0" },
            ],
          });
          if (!result) return;
          const record = await api.dischargePatient(btn.dataset.discharge, result);
          toast(`Discharged. Invoice total ${money(record.total)}.`);
          rerender();
        };
      });
    },
  };
}

export async function adminAppointments() {
  const appointments = await api.listAppointments();
  return {
    html: `
      <h1 class="page-title">Appointments</h1>
      <p class="page-sub">Review and approve booking requests.</p>
      <div class="card">
        ${table(
          ["Patient", "Doctor", "Scheduled", "Reason", "Status", ""],
          appointments,
          (a) => `
            <tr>
              <td><strong>${esc(a.patient_name)}</strong></td>
              <td>${esc(a.doctor?.name ?? "—")}<br /><span style="color:var(--slate-500);font-size:12px">${esc(a.doctor?.department_display ?? "")}</span></td>
              <td>${dateTime(a.scheduled_for)}</td>
              <td>${esc(a.description || "—")}</td>
              <td>${badge(a.status_display)}</td>
              <td>
                <div class="btn-row">
                  ${a.status === "PENDING" ? `<button class="btn btn-sm" data-approve-appt="${a.id}">Approve</button>
                     <button class="btn btn-sm btn-danger" data-reject-appt="${a.id}">Reject</button>` : ""}
                </div>
              </td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-approve-appt]").forEach((btn) => {
        btn.onclick = async () => {
          await api.approveAppointment(btn.dataset.approveAppt);
          toast("Appointment approved.");
          rerender();
        };
      });
      root.querySelectorAll("[data-reject-appt]").forEach((btn) => {
        btn.onclick = async () => {
          await api.rejectAppointment(btn.dataset.rejectAppt);
          toast("Appointment rejected.");
          rerender();
        };
      });
    },
  };
}

export async function adminInvoices() {
  const records = await api.listDischarges();
  return {
    html: `
      <h1 class="page-title">Invoices</h1>
      <p class="page-sub">Discharge records and downloadable bills.</p>
      <div class="card">
        ${table(
          ["#", "Patient", "Doctor", "Released", "Days", "Total", ""],
          records,
          (r) => `
            <tr>
              <td>${esc(r.id)}</td>
              <td><strong>${esc(r.patient_name)}</strong></td>
              <td>${esc(r.doctor_name || "—")}</td>
              <td>${dateOnly(r.release_date)}</td>
              <td>${esc(r.days_spent)}</td>
              <td><strong>${money(r.total)}</strong></td>
              <td><button class="btn btn-sm btn-outline" data-pdf="${r.id}">Download PDF</button></td>
            </tr>`
        )}
      </div>`,
    bind: bindPdfButtons,
  };
}

/* --------------------------------------------------------------- doctor --- */

export async function doctorDashboard() {
  const [appointments, patients] = await Promise.all([
    api.listAppointments(),
    api.listPatients(),
  ]);
  const pending = appointments.filter((a) => a.status === "PENDING").length;
  const upcoming = appointments.filter(
    (a) => a.status === "APPROVED" && new Date(a.scheduled_for) >= new Date()
  ).length;

  return {
    html: `
      <h1 class="page-title">Your practice</h1>
      <p class="page-sub">Appointments and patients assigned to you.</p>
      <div class="stat-grid">
        <div class="stat"><div class="stat-label">Assigned patients</div><div class="stat-value">${patients.length}</div></div>
        <div class="stat"><div class="stat-label">Upcoming</div><div class="stat-value">${upcoming}</div><div class="stat-hint">Approved and ahead</div></div>
        <div class="stat"><div class="stat-label">Awaiting approval</div><div class="stat-value">${pending}</div><div class="stat-hint">Admin has not approved yet</div></div>
      </div>`,
  };
}

export async function doctorAppointments() {
  const appointments = await api.listAppointments();
  return {
    html: `
      <h1 class="page-title">Appointments</h1>
      <p class="page-sub">Bookings where you are the attending doctor.</p>
      <div class="card">
        ${table(
          ["Patient", "Scheduled", "Reason", "Status", ""],
          appointments,
          (a) => `
            <tr>
              <td><strong>${esc(a.patient_name)}</strong></td>
              <td>${dateTime(a.scheduled_for)}</td>
              <td>${esc(a.description || "—")}</td>
              <td>${badge(a.status_display)}</td>
              <td>
                <div class="btn-row">
                  ${a.status === "APPROVED"
                    ? `<button class="btn btn-sm" data-writeup="${a.id}" data-name="${esc(a.patient_name)}">Write up</button>
                       <button class="btn btn-sm btn-outline" data-complete="${a.id}">Mark complete</button>`
                    : ""}
                </div>
              </td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-complete]").forEach((btn) => {
        btn.onclick = async () => {
          await api.completeAppointment(btn.dataset.complete);
          toast("Appointment marked complete.");
          rerender();
        };
      });
      root.querySelectorAll("[data-writeup]").forEach((btn) => {
        btn.onclick = () => writeUpConsultation(btn.dataset.writeup, btn.dataset.name, rerender);
      });
    },
  };
}

const WEEKDAYS = [
  "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
];

export async function doctorAvailability() {
  const profile = await api.myDoctorProfile();
  const windows = await api.availability(profile.id);

  return {
    html: `
      <h1 class="page-title">Your availability</h1>
      <p class="page-sub">
        Publish the hours you see patients. Patients can then only book the slots
        these windows produce — while you publish nothing, any time stays bookable.
      </p>
      <div class="card">
        <div class="record-head">
          <div class="card-title" style="margin:0">Weekly windows</div>
          <button class="btn btn-sm" id="add-window">Add a window</button>
        </div>
        ${table(
          ["Day", "From", "To", "Slot length", "Slots", ""],
          windows,
          (w) => `
            <tr>
              <td><strong>${esc(w.weekday_display)}</strong></td>
              <td>${esc(w.start_time.slice(0, 5))}</td>
              <td>${esc(w.end_time.slice(0, 5))}</td>
              <td>${esc(w.slot_minutes)} min</td>
              <td>${countSlots(w)}</td>
              <td><button class="btn btn-sm btn-danger" data-drop-window="${w.id}">Remove</button></td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelector("#add-window").onclick = async () => {
        const result = await modal({
          title: "Publish a window",
          submitLabel: "Publish",
          fields: [
            {
              name: "weekday", label: "Day", type: "select",
              options: WEEKDAYS.map((label, value) => ({ value, label })),
            },
            { name: "start_time", label: "From", type: "time", value: "09:00", required: true },
            { name: "end_time", label: "To", type: "time", value: "13:00", required: true },
            { name: "slot_minutes", label: "Slot length (minutes)", type: "number", min: 5, value: "30" },
          ],
        });
        if (!result) return;
        try {
          await api.addAvailability(profile.id, {
            ...result,
            weekday: Number(result.weekday),
            slot_minutes: Number(result.slot_minutes),
          });
          toast("Window published.");
          rerender();
        } catch (err) {
          if (err instanceof ApiError) toast(err.message, "error");
          else throw err;
        }
      };

      root.querySelectorAll("[data-drop-window]").forEach((btn) => {
        btn.onclick = () =>
          confirmed("Remove this window? Existing bookings are unaffected.", async () => {
            await api.removeAvailability(profile.id, btn.dataset.dropWindow);
            toast("Window removed.");
            rerender();
          });
      });
    },
  };
}

/** How many slots a window yields — the same arithmetic the server does. */
function countSlots(w) {
  const minutes = (t) => {
    const [h, m] = t.split(":").map(Number);
    return h * 60 + m;
  };
  const span = minutes(w.end_time) - minutes(w.start_time);
  return Math.max(Math.floor(span / (w.slot_minutes || 30)), 0);
}

export async function doctorRecords() {
  const records = await api.listRecords();
  return {
    html: `
      <h1 class="page-title">Consultation records</h1>
      <p class="page-sub">Write-ups from consultations you have held.</p>
      ${records.map(recordCard).join("") || `<div class="card"><div class="empty">No consultations written up yet.</div></div>`}`,
  };
}

export async function doctorPatients() {
  const patients = await api.listPatients();
  return {
    html: `
      <h1 class="page-title">Your patients</h1>
      <p class="page-sub">Only patients assigned to you are listed here.</p>
      <div class="card">
        ${table(
          ["Name", "Symptoms", "Mobile", "Admitted", "Days", "Status"],
          patients,
          (p) => `
            <tr>
              <td><strong>${esc(p.name)}</strong></td>
              <td>${esc(p.symptoms)}</td>
              <td>${esc(p.mobile || "—")}</td>
              <td>${dateOnly(p.admit_date)}</td>
              <td>${esc(p.days_admitted)}</td>
              <td>${p.is_discharged ? badge("Completed") : badge("Approved")}</td>
            </tr>`
        )}
      </div>`,
  };
}

/* -------------------------------------------------------------- patient --- */

export async function patientDashboard() {
  const [profile, appointments] = await Promise.all([
    api.myPatientProfile().catch(() => null),
    api.listAppointments(),
  ]);
  const next = appointments
    .filter((a) => a.status === "APPROVED" && new Date(a.scheduled_for) >= new Date())
    .sort((a, b) => new Date(a.scheduled_for) - new Date(b.scheduled_for))[0];

  return {
    html: `
      <h1 class="page-title">Welcome${profile ? `, ${esc(profile.name)}` : ""}</h1>
      <p class="page-sub">Your care summary.</p>
      <div class="stat-grid">
        <div class="stat"><div class="stat-label">Attending doctor</div>
          <div class="stat-value" style="font-size:19px">${esc(profile?.assigned_doctor?.name ?? "Not assigned")}</div>
          <div class="stat-hint">${esc(profile?.assigned_doctor?.department_display ?? "An admin will assign one")}</div></div>
        <div class="stat"><div class="stat-label">Appointments</div><div class="stat-value">${appointments.length}</div></div>
        <div class="stat"><div class="stat-label">Next visit</div>
          <div class="stat-value" style="font-size:19px">${next ? dateTime(next.scheduled_for) : "None booked"}</div></div>
      </div>
      ${profile ? `<div class="card"><div class="card-title">Your details</div>
        <p style="font-size:14px;color:var(--slate-700)"><strong>Symptoms:</strong> ${esc(profile.symptoms)}</p>
        <p style="font-size:14px;color:var(--slate-700);margin-top:6px"><strong>Admitted:</strong> ${dateOnly(profile.admit_date)} (${esc(profile.days_admitted)} days)</p>
      </div>` : ""}`,
  };
}

export async function patientDoctors() {
  const doctors = await api.listDoctors();
  return {
    html: `
      <h1 class="page-title">Find a doctor</h1>
      <p class="page-sub">Browse approved specialists and book an appointment.</p>
      <div class="card">
        ${table(
          ["Name", "Department", "Fee", ""],
          doctors,
          (d) => `
            <tr>
              <td><strong>${esc(d.name)}</strong></td>
              <td>${esc(d.department_display)}</td>
              <td>${money(d.consultation_fee)}</td>
              <td><button class="btn btn-sm" data-book="${d.id}" data-name="${esc(d.name)}">Book</button></td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-book]").forEach((btn) => {
        btn.onclick = () => bookWith(btn.dataset.book, btn.dataset.name, rerender);
      });
    },
  };
}

export async function patientAppointments() {
  const appointments = await api.listAppointments();
  return {
    html: `
      <h1 class="page-title">My appointments</h1>
      <p class="page-sub">Bookings you have made and their approval status.</p>
      <div class="card">
        ${table(
          ["Doctor", "Scheduled", "Reason", "Status", ""],
          appointments,
          (a) => `
            <tr>
              <td><strong>${esc(a.doctor?.name ?? "—")}</strong><br /><span style="color:var(--slate-500);font-size:12px">${esc(a.doctor?.department_display ?? "")}</span></td>
              <td>${dateTime(a.scheduled_for)}</td>
              <td>${esc(a.description || "—")}</td>
              <td>${badge(a.status_display)}</td>
              <td>${["PENDING", "APPROVED"].includes(a.status) ? `<button class="btn btn-sm btn-outline" data-cancel="${a.id}">Cancel</button>` : ""}</td>
            </tr>`
        )}
      </div>`,
    bind(root, rerender) {
      root.querySelectorAll("[data-cancel]").forEach((btn) => {
        btn.onclick = () =>
          confirmed("Cancel this appointment?", async () => {
            await api.cancelAppointment(btn.dataset.cancel);
            toast("Appointment cancelled.");
            rerender();
          });
      });
    },
  };
}

export async function patientInvoices() {
  const records = await api.listDischarges();
  return {
    html: `
      <h1 class="page-title">My invoices</h1>
      <p class="page-sub">Bills issued when you were discharged.</p>
      <div class="card">
        ${table(
          ["#", "Doctor", "Released", "Days", "Total", ""],
          records,
          (r) => `
            <tr>
              <td>${esc(r.id)}</td>
              <td>${esc(r.doctor_name || "—")}</td>
              <td>${dateOnly(r.release_date)}</td>
              <td>${esc(r.days_spent)}</td>
              <td><strong>${money(r.total)}</strong></td>
              <td><button class="btn btn-sm btn-outline" data-pdf="${r.id}">Download PDF</button></td>
            </tr>`
        )}
      </div>`,
    bind: bindPdfButtons,
  };
}

export async function patientRecords() {
  const records = await api.listRecords();
  return {
    html: `
      <h1 class="page-title">My medical history</h1>
      <p class="page-sub">Diagnoses and prescriptions from your consultations.</p>
      ${records.map(recordCard).join("") || `<div class="card"><div class="empty">No consultations recorded yet.</div></div>`}`,
  };
}

/* --------------------------------------------------------------- shared --- */

/** Tomorrow as YYYY-MM-DD, the default day when booking. */
function tomorrow() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

/** One consultation write-up, rendered the same way for every role. */
function recordCard(r) {
  const prescriptions = r.prescriptions ?? [];
  return `
    <div class="card">
      <div class="record-head">
        <div>
          <div class="card-title" style="margin:0">${esc(r.diagnosis)}</div>
          <div class="record-meta">
            ${esc(r.doctor_name || "—")}${r.department ? ` · ${esc(r.department)}` : ""}
            · ${dateTime(r.scheduled_for || r.created_at)}
          </div>
        </div>
        ${r.follow_up_on ? `<div class="record-followup">Follow-up ${dateOnly(r.follow_up_on)}</div>` : ""}
      </div>
      ${r.notes ? `<p class="record-notes">${esc(r.notes)}</p>` : ""}
      ${
        prescriptions.length
          ? table(
              ["Medicine", "Dosage", "Frequency", "Duration", "Instructions"],
              prescriptions,
              (p) => `
                <tr>
                  <td><strong>${esc(p.medicine)}</strong></td>
                  <td>${esc(p.dosage || "—")}</td>
                  <td>${esc(p.frequency || "—")}</td>
                  <td>${p.duration_days ? `${esc(p.duration_days)} days` : "—"}</td>
                  <td>${esc(p.instructions || "—")}</td>
                </tr>`
            )
          : `<div class="empty" style="padding:14px">No medicines prescribed.</div>`
      }
    </div>`;
}

/**
 * Parse the prescription textarea into the structured lines the API expects.
 *
 * One medicine per line, fields separated by "|":
 *   Amoxicillin | 500mg | Twice daily | 5 | After food
 * Only the medicine is required, so a doctor in a hurry can type just a name.
 */
function parsePrescriptions(text) {
  return (text || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [medicine, dosage, frequency, duration, instructions] = line
        .split("|")
        .map((part) => part.trim());
      const days = Number.parseInt(duration, 10);
      return {
        medicine,
        dosage: dosage || "",
        frequency: frequency || "",
        duration_days: Number.isNaN(days) ? null : days,
        instructions: instructions || "",
      };
    });
}

async function writeUpConsultation(appointmentId, patientName, rerender) {
  const result = await modal({
    title: `Write up — ${patientName}`,
    submitLabel: "Save record",
    fields: [
      { name: "diagnosis", label: "Diagnosis", required: true },
      { name: "notes", label: "Clinical notes", type: "textarea" },
      { name: "follow_up_on", label: "Follow-up date (optional)", type: "date" },
      {
        name: "prescriptions",
        label: "Prescriptions — one per line: medicine | dosage | frequency | days | instructions",
        type: "textarea",
      },
    ],
  });
  if (!result) return;

  try {
    await api.createRecord({
      appointment_id: Number(appointmentId),
      diagnosis: result.diagnosis,
      notes: result.notes,
      follow_up_on: result.follow_up_on || null,
      prescriptions: parsePrescriptions(result.prescriptions),
    });
    toast("Consultation recorded. The appointment is now complete.");
    rerender();
  } catch (err) {
    if (err instanceof ApiError) toast(err.message, "error");
    else throw err;
  }
}

async function bookWith(doctorId, doctorName, rerender) {
  // Step one: which day? Slots only exist relative to a date, so the day has to
  // be settled before the server can say what is free.
  const day = await modal({
    title: `Book with ${doctorName}`,
    submitLabel: "See open slots",
    fields: [
      { name: "date", label: "Which day?", type: "date", value: tomorrow(), required: true },
    ],
  });
  if (!day) return;

  let schedule;
  try {
    schedule = await api.slots(doctorId, day.date);
  } catch (err) {
    if (!(err instanceof ApiError)) throw err;
    return toast(err.message, "error");
  }

  // A doctor who publishes no windows is still bookable at any time, so fall
  // back to asking for a time rather than showing an empty slot list.
  const timeField = schedule.publishes_availability
    ? {
        name: "scheduled_for", label: "Open slots", type: "select",
        options: schedule.slots.map((s) => ({ value: s, label: dateTime(s) })),
      }
    : { name: "scheduled_for", label: "Date and time", type: "datetime-local", required: true };

  if (schedule.publishes_availability && !schedule.slots.length) {
    return toast(`${doctorName} has no free slots on ${day.date}.`, "warning");
  }

  const result = await modal({
    title: `Book with ${doctorName}`,
    submitLabel: "Request appointment",
    fields: [timeField, { name: "description", label: "Reason for visit", type: "textarea" }],
  });
  if (!result) return;

  try {
    await api.bookAppointment({
      doctor_id: Number(doctorId),
      // A slot arrives as a full ISO instant already; a typed datetime-local is
      // wall-clock text, so it goes through Date to become one.
      scheduled_for: schedule.publishes_availability
        ? result.scheduled_for
        : new Date(result.scheduled_for).toISOString(),
      description: result.description,
    });
    toast("Requested. An administrator will confirm it shortly.");
    rerender();
  } catch (err) {
    if (err instanceof ApiError) toast(err.message, "error");
    else throw err;
  }
}

function bindPdfButtons(root) {
  root.querySelectorAll("[data-pdf]").forEach((btn) => {
    btn.onclick = async () => {
      btn.disabled = true;
      try {
        const blob = await api.invoicePdf(btn.dataset.pdf);
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `invoice-${btn.dataset.pdf}.pdf`;
        link.click();
        URL.revokeObjectURL(url);
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    };
  });
}
