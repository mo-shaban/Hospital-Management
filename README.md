<div align="center">

<img src="hospital_management/static/description/icon.png" width="96" alt="Hospital Management icon"/>

# Hospital Management for Odoo 18

**Patients · Appointments · Waiting Room · Prescriptions · Admissions & Bed Board · Laboratory · Patient Portal**

إدارة المستشفيات والعيادات على أودو 18، بالعربية والإنجليزية

[![Odoo 18.0](https://img.shields.io/badge/Odoo-18.0-714B67?logo=odoo&logoColor=white)](https://www.odoo.com)
[![License: LGPL-3](https://img.shields.io/badge/License-LGPL--3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Tests](https://img.shields.io/badge/tests-36%20passing-brightgreen)](#-tests)
[![Languages](https://img.shields.io/badge/i18n-English%20%7C%20العربية-0E7490)](hospital_management/i18n)

<img src="hospital_management/static/description/banner.png" alt="Hospital Management banner" width="760"/>

</div>

---

## Overview

**Hospital Management** is a free, open-source Odoo 18 app for hospitals, polyclinics and
private clinics. It covers the patient's whole journey: online booking, reception and
check-in, the consultation with vital signs and a prescription, laboratory tests, inpatient
admission on a live bed board, and discharge.

It was built with the realities of the **Egyptian and Saudi** markets in mind: national ID /
Iqama, insurance details, **full Arabic translation with right-to-left layout**, and strict
**medical confidentiality**. Receptionists never see diagnoses, and doctors only see their
own patients' clinical data.

It depends only on Odoo's `mail` (Discuss) and `portal` modules. No Accounting, Website or
Enterprise module is needed, so it installs on any Odoo 18 Community or Enterprise database.

## Table of contents

- [Features](#-features)
- [Screenshots](#-screenshots)
- [Workflows](#-workflows)
- [Data model](#-data-model)
- [Roles and security](#-roles-and-security)
- [Technical highlights](#-technical-highlights)
- [Installation](#-installation)
- [Try the demo](#-try-the-demo)
- [Tests](#-tests)
- [Project structure](#-project-structure)
- [Roadmap](#-roadmap)
- [License and author](#-license-and-author)

## ✨ Features

### 🧑‍⚕️ Patients
- Automatic patient ID (`PAT00001`) and search by name, ID, national ID or phone
- National ID / Iqama (unique), nationality, gender, marital status, **age computed** from the date of birth (in years, months or days for newborns)
- **Blood type, allergies and chronic diseases**, shown in red on every appointment and printed on every report
- Emergency contact, insurance company, policy number and expiry
- Patient file with **visit history, medication history and lab results**
- A contact is created automatically for emails and the patient portal

### 📅 Appointments and waiting room
- Calendar per doctor, list, kanban, pivot and graph views
- **Double bookings are blocked**: a doctor, or a patient, cannot have two overlapping appointments (cancelled and no-show slots are free again)
- Workflow: `Requested → Confirmed → Checked In → In Consultation → Done`, plus `No Show` and `Cancelled`
- **Waiting room board** for today, with check-in time and the measured **waiting time**
- Duration and consultation fee taken from the doctor, urgent priority
- **Confirmation email** and an automatic **reminder the day before** (scheduled action)

### 🩺 Consultation and prescriptions
- **Vital signs**: temperature, blood pressure, pulse, respiratory rate, SpO2, weight, height, with **BMI** and BMI category computed
- Chief complaint, examination findings, diagnosis and treatment plan
- **Prescription** lines: medicine, dose, frequency, route, number of days, instructions
- Medicine catalog (brand, generic name, form, strength, default dose and route)
- **Printable prescription** (PDF) with doctor, license number, patient allergies and a signature line
- **Book follow-up** in one click from the *next visit* date

### 🛏️ Admissions and bed board
- Departments, wards (general, ICU, pediatric, maternity, private...) and beds
- **Live bed board**: free, occupied and out-of-service beds, grouped by ward, with patient and doctor
- Integrity rules: a bed holds one patient, a patient has one active admission, no admission in a bed out of service
- **Bed transfer** tracked in the chatter, **length of stay** computed
- **Discharge wizard** (condition, summary, instructions) and printable **discharge summary**

### 🧪 Laboratory
- Test catalog with category, sample type, unit and **normal range** (numeric or qualitative)
- Workflow: `Requested → Sample Collected → Results Ready`
- Results outside the range are **flagged Low / High** automatically, highlighted in red
- On validation, the requesting doctor gets an **activity** ("Abnormal lab results: ...")
- Printable lab report

### 🌐 Patient portal
- **Online booking** at `/my/appointments/book`: the patient chooses a doctor, a date and a time; conflicts and past dates are refused, and spam is limited to 3 pending requests
- Upcoming appointments and history at `/my/appointments`
- Diagnosis, prescription and lab results of finished visits, with **PDF download**
- Privacy by design: a portal user only sees the patient linked to **their own contact**, never the records of relatives or employees of their company

### 📊 Dashboard and reporting
- OWL dashboard: today's appointments, waiting room, **average waiting time**, requests to confirm, inpatients, **free beds**, lab tests to process and abnormal results
- Today's schedule, **bed occupancy per ward**, appointments of the month by department
- Every figure opens the matching list; each user only sees the figures their role allows
- Pivot and graph analysis of appointments, admissions and prescriptions

### 🌍 Arabic and English
- 540+ terms translated: menus, views, reports, emails, portal and dashboard
- Right-to-left layout handled by Odoo

## 📸 Screenshots

| Dashboard | Waiting room |
|---|---|
| ![Dashboard](hospital_management/static/description/screenshot_dashboard.png) | ![Waiting room](hospital_management/static/description/screenshot_waiting_room.png) |
| **Appointment with vital signs** | **Prescription** |
| ![Appointment](hospital_management/static/description/screenshot_appointment.png) | ![Prescription](hospital_management/static/description/screenshot_prescription.png) |
| **Bed board** | **Lab results with flags** |
| ![Bed board](hospital_management/static/description/screenshot_bed_board.png) | ![Lab](hospital_management/static/description/screenshot_lab.png) |
| **Appointment calendar** | **Patient file** |
| ![Calendar](hospital_management/static/description/screenshot_calendar.png) | ![Patient](hospital_management/static/description/screenshot_patient.png) |
| **Patient portal** | **Online booking** |
| ![Portal](hospital_management/static/description/screenshot_portal_detail.png) | ![Booking](hospital_management/static/description/screenshot_portal_booking.png) |
| **Prescription PDF** | **Arabic (RTL)** |
| ![Report](hospital_management/static/description/screenshot_report.png) | ![Arabic](hospital_management/static/description/screenshot_dashboard_ar.png) |

## 🔄 Workflows

### Appointment

```mermaid
stateDiagram-v2
    [*] --> Requested: reception or patient portal
    Requested --> Confirmed: Confirm (email sent)
    Requested --> CheckedIn: Check In (walk-in)
    Confirmed --> CheckedIn: Check In
    CheckedIn --> InConsultation: Start Consultation (doctor)
    Confirmed --> InConsultation: Start Consultation
    InConsultation --> Done: Finish
    CheckedIn --> Done: Finish
    Requested --> NoShow
    Confirmed --> NoShow
    Requested --> Cancelled
    Confirmed --> Cancelled
    CheckedIn --> Cancelled
    NoShow --> Requested: Reset
    Cancelled --> Requested: Reset
    Done --> [*]
```

### Admission and laboratory

```mermaid
flowchart LR
    A[Appointment] -->|Admit Patient| B[Admission: Draft]
    B -->|Admit, bed becomes occupied| C[Admitted]
    C -->|Discharge wizard, bed is free again| D[Discharged]
    A -->|Request Lab Test| L1[Lab: Requested]
    C -->|Request Lab Test| L1
    L1 -->|Sample collected| L2[Sample Collected]
    L2 -->|Validate, Low/High flags| L3[Results Ready]
    L3 -->|activity| DR((Doctor))
    L3 -->|PDF| P((Patient portal))
```

## 🗂️ Data model

```mermaid
erDiagram
    hospital_patient ||--o{ hospital_appointment : has
    hospital_patient ||--o{ hospital_admission : has
    hospital_patient ||--o{ hospital_lab_request : has
    hospital_patient }o--|| res_partner : "contact (portal)"
    hospital_patient }o--o{ hospital_allergy : allergies
    hospital_patient }o--o{ hospital_chronic_disease : "chronic diseases"
    hospital_doctor ||--o{ hospital_appointment : sees
    hospital_doctor }o--|| res_users : login
    hospital_doctor }o--|| hospital_specialty : specialty
    hospital_doctor }o--|| hospital_department : department
    hospital_appointment ||--o{ hospital_prescription_line : prescription
    hospital_prescription_line }o--|| hospital_medicine : medicine
    hospital_appointment ||--o{ hospital_lab_request : requests
    hospital_admission ||--o{ hospital_lab_request : requests
    hospital_lab_request ||--o{ hospital_lab_result : results
    hospital_lab_result }o--|| hospital_lab_test : test
    hospital_department ||--o{ hospital_ward : wards
    hospital_ward ||--o{ hospital_bed : beds
    hospital_bed ||--o{ hospital_admission : occupied_by
```

| Model | Purpose |
|---|---|
| `hospital.patient` | Patient file, demographics, allergies, insurance |
| `hospital.doctor` | Doctor, specialty, department, fee, linked Odoo user |
| `hospital.appointment` | Scheduling, queue timestamps, vital signs, clinical notes |
| `hospital.prescription.line` / `hospital.medicine` | Prescriptions and medicine catalog |
| `hospital.department` / `hospital.ward` / `hospital.bed` | Hospital structure and bed occupancy |
| `hospital.admission` | Inpatient stay, bed, discharge |
| `hospital.lab.test` / `hospital.lab.request` / `hospital.lab.result` | Laboratory catalog, requests and results |
| `hospital.specialty`, `hospital.allergy`, `hospital.chronic.disease` | Configuration tags |

## 🔐 Roles and security

Four groups under **Settings → Users → Hospital**. The *Manager* includes the three others.

| | Receptionist | Doctor | Lab Technician | Manager |
|---|:---:|:---:|:---:|:---:|
| Patients (demographics, allergies) | ✏️ | ✏️ | 👁️ | ✏️ |
| Appointments, check-in, vital signs | ✏️ all | ✏️ **own** | 👁️ | ✏️ all |
| Diagnosis, clinical notes, prescriptions | ❌ | ✏️ **own** | ❌ | ✏️ |
| Admissions and bed board | ✏️ | ✏️ **own** | 👁️ | ✏️ |
| Discharge and discharge summary | ❌ | ✏️ | ❌ | ✏️ |
| Lab requests and results | ❌ | ✏️ **own** | ✏️ all | ✏️ |
| Configuration and reporting | ❌ | ❌ | test catalog | ✏️ |

How it is enforced:
- **Access rights** (`ir.model.access.csv`) per model and group.
- **Record rules**: a doctor sees appointments, admissions, prescriptions and lab requests where `doctor_id.user_id = user`.
- **Field-level groups** on clinical fields (`diagnosis`, `examination`, `prescription_line_ids`...): they are removed from the views and refused by the ORM for receptionists, not just hidden.
- Integrity checks run with `sudo()` so that a doctor cannot double-book a slot they cannot see.
- **Portal**: every route filters on the patient linked to the logged-in contact before reading with `sudo()`. Booking is protected by CSRF, validated on the server and rate-limited.

## 🛠️ Technical highlights

What this module shows, for reviewers and Odoo developers:

- **Odoo 18 conventions**: `<list>` views, `invisible="..."` expressions, `<chatter/>`, new kanban `card` templates, `_read_group`, `has_access`, `@api.model_create_multi`
- **ORM**: stored computed fields (bed state, BMI, lab flags, waiting time), `@api.constrains` overlap checks, SQL constraints, `_rec_names_search`, `group_expand` on selection fields
- **OWL** client action for the dashboard, with role-aware data from a single RPC
- **QWeb PDF reports** (prescription, discharge summary, lab results) with a shared patient block
- **Portal controllers** extending `CustomerPortal`, with home counters, breadcrumbs and a booking form
- **Mail templates** posted with `message_post_with_source`, a **cron** for reminders, activities for doctors
- **Transient wizard** for discharge
- **i18n**: `.pot` and a complete `ar.po`, generated from Odoo's exporter
- **Tests**: `TransactionCase` for business rules and security, `HttpCase` for the portal

## 📦 Installation

1. Clone the repository into a folder of your addons path:
   ```bash
   git clone https://github.com/mo-shaban/Hospital-Management.git
   ```
2. Add the folder to `addons_path` in your Odoo configuration and restart Odoo.
3. Activate the developer mode, go to **Apps → Update Apps List**, search for
   **Hospital Management** and click **Install**.
4. Give users a role in **Settings → Users → Hospital**, then create departments, doctors,
   wards and beds in **Hospital → Configuration**.

Command line:

```bash
odoo-bin -c odoo.conf --addons-path=addons,/path/to/Hospital-Management -d mydb -i hospital_management
```

For Arabic, install the language in **Settings → Languages**. The module's translations load automatically.

## 🎮 Try the demo

Install on a database **with demo data**. You get 6 doctors, 11 patients, today's waiting
room, past visits with prescriptions, 5 wards with 25 beds, admissions and lab results.

| Login | Password | What you see |
|---|---|---|
| `admin` | `admin` | Manager: everything |
| `demo` | `demo` | Doctor *Dr. Marc Demo*: own patients and clinical data only |
| `portal` | `portal` | Patient *Joel Willis* in the portal at `/my/appointments` |

## ✅ Tests

```bash
odoo-bin -c odoo.conf --addons-path=addons,/path/to/Hospital-Management \
    -d test_db -i hospital_management --test-tags /hospital_management --stop-after-init
```

36 tests cover:

| File | What is tested |
|---|---|
| `test_patient.py` | Patient ID sequence, automatic contact, name sync, age, unique national ID |
| `test_appointment.py` | Defaults from the doctor, doctor and patient double booking, full workflow, waiting time, BMI, prescriptions, follow-up, reminder cron, dashboard |
| `test_admission.py` | Admission and discharge, bed occupancy, occupied bed, patient admitted twice, out-of-service bed, transfer, length of stay |
| `test_lab.py` | Low / Normal / High flags, validation rules, activity for the doctor |
| `test_security.py` | Doctor sees only own records, receptionist cannot read clinical data, lab technician rights, dashboard per role |
| `test_portal.py` | Portal isolation, prescription download, online booking (conflict, past date), patient creation |

## 📁 Project structure

```
hospital_management/
├── __manifest__.py
├── controllers/portal.py          # patient portal and online booking
├── data/                          # sequences, mail templates, reminder cron
├── demo/demo.xml                  # realistic demo data (relative dates)
├── i18n/                          # hospital_management.pot, ar.po
├── models/
│   ├── hospital_patient.py
│   ├── hospital_doctor.py
│   ├── hospital_appointment.py    # workflow, overlap checks, dashboard data
│   ├── hospital_prescription.py
│   ├── hospital_ward.py           # wards, beds, bed state
│   ├── hospital_admission.py
│   ├── hospital_lab.py            # catalog, requests, results and flags
│   └── hospital_config.py         # departments, specialties, allergies...
├── report/report_templates.xml    # prescription, discharge summary, lab report
├── security/                      # groups, record rules, access rights
├── static/
│   ├── description/               # app store page, icon, screenshots
│   └── src/dashboard/             # OWL dashboard (JS, XML, SCSS)
├── tests/
├── views/
└── wizard/                        # discharge wizard
```

## 🗺️ Roadmap

- [ ] Invoicing bridge (`hospital_management_account`): consultation fees, lab tests and bed days
- [ ] Pharmacy stock bridge: medicines as products, dispensing from prescriptions
- [ ] Doctor working hours and free-slot suggestions for online booking
- [ ] Surgery / operating-room scheduling
- [ ] ICD-10 diagnosis codes
- [ ] SMS / WhatsApp reminders

Ideas and pull requests are welcome. Please open an issue first for larger changes.

## 📄 License and author

Released under the **[LGPL-3](LICENSE)** license, like Odoo Community.

Made by **[Mohamed Shaban](https://github.com/mo-shaban)**, Odoo developer.
See also **[Lawyer Case Management](https://github.com/mo-shaban/Lawyer-Management)** for law firms.

If this module is useful to you, please ⭐ the repository.
