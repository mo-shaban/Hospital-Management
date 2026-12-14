from datetime import datetime, timedelta

from odoo.tests.common import TransactionCase, new_test_user


class HospitalCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, mail_create_nolog=True))
        cls.receptionist = new_test_user(cls.env, "hm_reception", groups="hospital_management.group_hospital_receptionist")
        cls.lab_user = new_test_user(cls.env, "hm_lab", groups="hospital_management.group_hospital_lab")
        cls.doctor_user_a = new_test_user(cls.env, "hm_doc_a", groups="hospital_management.group_hospital_doctor")
        cls.doctor_user_b = new_test_user(cls.env, "hm_doc_b", groups="hospital_management.group_hospital_doctor")
        cls.manager = new_test_user(cls.env, "hm_manager", groups="hospital_management.group_hospital_manager")

        cls.department = cls.env["hospital.department"].create({"name": "Test Department"})
        Doctor = cls.env["hospital.doctor"]
        cls.doctor_a = Doctor.create({
            "name": "Dr. A", "user_id": cls.doctor_user_a.id, "department_id": cls.department.id,
            "consultation_fee": 300, "slot_duration": 0.5,
        })
        cls.doctor_b = Doctor.create({"name": "Dr. B", "user_id": cls.doctor_user_b.id, "slot_duration": 1})
        Patient = cls.env["hospital.patient"]
        cls.patient = Patient.create({"name": "Test Patient", "email": "patient@example.com", "gender": "male"})
        cls.patient_2 = Patient.create({"name": "Second Patient"})

        cls.ward = cls.env["hospital.ward"].create({
            "name": "Test Ward", "department_id": cls.department.id,
            "bed_ids": [(0, 0, {"name": "B1"}), (0, 0, {"name": "B2"})],
        })
        cls.bed_1, cls.bed_2 = cls.ward.bed_ids.sorted("name")

        cls.medicine = cls.env["hospital.medicine"].create({
            "name": "Testamol", "strength": "500 mg", "default_dose": "1 tablet", "route": "oral",
        })
        LabTest = cls.env["hospital.lab.test"]
        cls.test_glucose = LabTest.create({"name": "Glucose", "unit": "mg/dL", "normal_min": 70, "normal_max": 100})
        cls.test_covid = LabTest.create({"name": "Covid", "normal_text": "Negative"})

        cls.tomorrow_9 = datetime.combine(datetime.now().date() + timedelta(days=1), datetime.min.time()).replace(hour=9)

    @classmethod
    def make_appointment(cls, doctor=None, patient=None, start=None, **vals):
        return cls.env["hospital.appointment"].create({
            "patient_id": (patient or cls.patient).id,
            "doctor_id": (doctor or cls.doctor_a).id,
            "start": start or cls.tomorrow_9,
            **vals,
        })
