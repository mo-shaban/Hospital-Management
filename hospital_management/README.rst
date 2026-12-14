===================
Hospital Management
===================

Hospital and clinic management for Odoo 18, in English and Arabic.
Depends only on Discuss (``mail``) and ``portal``.

Features
========

* **Patients**: automatic patient ID, national ID / Iqama, age, blood type, allergies,
  chronic diseases, emergency contact and insurance; visit, medication and lab history.
* **Appointments**: calendar per doctor, blocked double bookings (doctor or patient),
  Requested / Confirmed / Checked In / In Consultation / Done / No Show, confirmation
  email and reminder the day before.
* **Waiting room**: today's board with the waiting time of each patient.
* **Consultation**: vital signs with BMI, chief complaint, examination, diagnosis,
  treatment plan, prescription lines and printable prescription; follow-up in one click.
* **Admissions**: departments, wards and beds, live bed board, bed transfer,
  discharge wizard and discharge summary.
* **Laboratory**: test catalog with normal ranges, sample collection, validation,
  Low / High flags and an activity for the requesting doctor; printable report.
* **Patient portal**: online booking at ``/my/appointments/book``, appointments,
  prescriptions and lab results.
* **Dashboard** and pivot / graph reporting.

Configuration
=============

#. Give users a role in Settings > Users > Hospital.
#. Create departments, doctors (linked to their Odoo user), wards and beds in
   Hospital > Configuration.

Access rights
=============

* *Receptionist*: patients, scheduling, check-in, vital signs, admissions and beds.
  Diagnoses, prescriptions and lab results are hidden (field-level groups).
* *Doctor*: clinical data of their own appointments, admissions and lab requests.
* *Lab Technician*: lab requests and results, read-only patients.
* *Manager*: everything, configuration and reporting.
* Portal users: only the appointments, prescriptions and lab results of the patient
  linked to their own contact.

Changelog
=========

18.0.1.0.0
----------

First release.

Author
======

Mohamed Shaban - https://github.com/mo-shaban
