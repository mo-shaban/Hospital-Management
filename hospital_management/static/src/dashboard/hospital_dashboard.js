import { Component, onWillStart, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class HospitalDashboard extends Component {
    static template = "hospital_management.HospitalDashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.data = await this.orm.call("hospital.appointment", "get_dashboard_data", []);
    }

    get todayDomain() {
        const d = this.state.data;
        return [["start", ">=", d.day_start], ["start", "<", d.day_end]];
    }

    get kpis() {
        const d = this.state.data;
        const k = d.kpi;
        const kpis = [
            {
                key: "today", icon: "fa-calendar-check-o", label: _t("Appointments Today"), value: k.today,
                open: () => this.openList("hospital.appointment", _t("Appointments Today"),
                    [...this.todayDomain, ["state", "not in", ["cancelled", "no_show"]]]),
            },
            {
                key: "waiting", icon: "fa-hourglass-half", label: _t("In the Waiting Room"), value: k.waiting,
                warn: k.waiting > 5,
                open: () => this.openList("hospital.appointment", _t("Waiting Room"),
                    [...this.todayDomain, ["state", "=", "arrived"]]),
            },
            {
                key: "avg_wait", icon: "fa-clock-o", label: _t("Average Wait (min)"), value: k.avg_wait,
                warn: k.avg_wait > 30,
            },
            {
                key: "requests", icon: "fa-inbox", label: _t("Requests to Confirm"), value: k.requests,
                warn: k.requests > 0,
                open: () => this.openList("hospital.appointment", _t("Requests to Confirm"),
                    [["state", "=", "draft"], ["start", ">=", d.day_start]]),
            },
        ];
        if (d.admitted !== null) {
            kpis.push({
                key: "admitted", icon: "fa-bed", label: _t("Inpatients"), value: d.admitted,
                open: () => this.openList("hospital.admission", _t("Inpatients"), [["state", "=", "admitted"]]),
            });
        }
        if (d.beds_total !== undefined) {
            kpis.push({
                key: "beds", icon: "fa-h-square", label: _t("Free Beds"),
                value: `${d.beds_free} / ${d.beds_total}`, warn: d.beds_total > 0 && d.beds_free === 0,
                open: () => this.openAction("hospital_management.action_hospital_bed_board"),
            });
        }
        if (d.pending_labs !== null) {
            kpis.push({
                key: "labs", icon: "fa-flask", label: _t("Lab Tests to Process"), value: d.pending_labs,
                open: () => this.openList("hospital.lab.request", _t("Lab Tests to Process"),
                    [["state", "in", ["requested", "collected"]]]),
            });
            kpis.push({
                key: "abnormal", icon: "fa-exclamation-triangle", label: _t("Abnormal Results (7 days)"),
                value: d.abnormal_labs, warn: d.abnormal_labs > 0,
                open: () => this.openList("hospital.lab.request", _t("Abnormal Results"),
                    [["state", "=", "done"], ["abnormal_count", ">", 0]]),
            });
        }
        return kpis;
    }

    get maxDepartment() {
        return Math.max(1, ...this.state.data.departments.map((d) => d.count));
    }

    fmtTime(value) {
        return formatDateTime(deserializeDateTime(value), { format: "HH:mm" });
    }

    stateClass(state) {
        return {
            draft: "text-bg-warning",
            confirmed: "text-bg-info",
            arrived: "text-bg-primary",
            in_consultation: "text-bg-warning",
            done: "text-bg-success",
        }[state] || "text-bg-light";
    }

    openList(resModel, name, domain) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: resModel,
            views: [[false, "list"], [false, "form"]],
            domain,
        });
    }

    openRecord(resModel, resId) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            res_id: resId,
            views: [[false, "form"]],
        });
    }

    openDepartment(department) {
        const domain = [["state", "not in", ["cancelled", "no_show"]]];
        domain.push(department.id ? ["department_id", "=", department.id] : ["department_id", "=", false]);
        return this.openList("hospital.appointment", department.name, domain);
    }

    openWard(ward) {
        return this.action.doAction("hospital_management.action_hospital_bed_board", {
            additionalContext: { search_default_ward_id: ward.id },
        });
    }

    openAction(xmlId) {
        return this.action.doAction(xmlId);
    }
}

registry.category("actions").add("hospital_dashboard", HospitalDashboard);
