import {
    apiRequest,
    asArray,
    buildHref,
    buildUserLinkMaps,
    escapeHtml,
    formatCurrency,
    formatDate,
    formatNumber,
    getLinkedUserForProfile,
    getProfileLinkState,
    renderEmptyState,
    renderErrorState,
    renderStatusBadge,
    requireSession
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderListCard, renderMiniCard, renderStatCard } from "./components/card.js";
import { renderFormGrid, serializeForm } from "./components/form.js";
import { openModal, closeModal } from "./components/modal.js";
import { registerAssistantContext } from "./components/chatbot.js";

let session = null;
let pageRoot = null;
let allStaff = [];
let filteredStaff = [];
let selectedStaffId = null;
let userLinkMaps = buildUserLinkMaps([]);

function canViewUserLinks() {
    return String(session?.role || "").toUpperCase() === "ADMIN";
}

function staffName(staff) {
    return [staff.firstName, staff.lastName].filter(Boolean).join(" ") || "Unnamed staff member";
}

function getStaffLinkInfo(staff) {
    if (!canViewUserLinks()) {
        return {
            label: "Admin View",
            description: "Linked account visibility is available to admins.",
            tone: "info"
        };
    }
    return getProfileLinkState(getLinkedUserForProfile(userLinkMaps, "Staff", staff.staffId));
}

function transformStaff(staff) {
    return {
        ...staff,
        linkInfo: getStaffLinkInfo(staff)
    };
}

function getStaffPayload(values) {
    return {
        staffCode: values.staffCode || null,
        firstName: values.firstName || null,
        lastName: values.lastName || null,
        dob: values.dob || null,
        gender: values.gender || null,
        phoneNumber: values.phoneNumber || null,
        email: values.email || null,
        hireDate: values.hireDate || null,
        role: values.role || null,
        department: values.department || null,
        address: values.address || null,
        salary: values.salary || null
    };
}

function applyFilters() {
    const searchValue = document.getElementById("staff-search").value.trim().toLowerCase();
    const roleValue = document.getElementById("staff-role-filter").value;

    filteredStaff = allStaff.filter(function (staff) {
        const haystack = [
            staffName(staff),
            staff.staffCode,
            staff.email,
            staff.phoneNumber,
            staff.role,
            staff.department
        ].join(" ").toLowerCase();
        const matchesSearch = !searchValue || haystack.includes(searchValue);
        const matchesRole = !roleValue || staff.role === roleValue;
        return matchesSearch && matchesRole;
    });

    renderStaffTable();
}

function renderRoleFilter() {
    const roles = Array.from(new Set(allStaff.map(function (staff) {
        return staff.role || "";
    }).filter(Boolean))).sort();

    document.getElementById("staff-role-filter").innerHTML = '<option value="">All Roles</option>' + roles.map(function (role) {
        return '<option value="' + escapeHtml(role) + '">' + escapeHtml(role) + "</option>";
    }).join("");
}

function renderStaffTable() {
    const target = document.getElementById("staff-table");

    if (!filteredStaff.length) {
        target.innerHTML = '<tr><td colspan="7">' + renderEmptyState("No staff profiles match the current filters.") + "</td></tr>";
        return;
    }

    target.innerHTML = filteredStaff.map(function (staff) {
        return [
            '<tr><td><strong>',
            escapeHtml(staffName(staff)),
            '</strong><br><span class="muted">',
            escapeHtml(staff.staffCode || "Code pending"),
            '</span></td><td>',
            escapeHtml(staff.role || "--"),
            '</td><td>',
            escapeHtml(staff.department || "--"),
            '</td><td>',
            escapeHtml(formatDate(staff.hireDate)),
            '</td><td><div class="list-stack tight-stack"><div>',
            renderStatusBadge(staff.linkInfo.label),
            '</div><span class="muted">',
            escapeHtml(staff.linkInfo.description),
            '</span></div></td><td>',
            escapeHtml(staff.email || "--"),
            '</td><td><div class="button-row"><button class="button-secondary compact-button" type="button" data-staff-view="',
            escapeHtml(staff.staffId),
            '">View</button><button class="button-quiet compact-button" type="button" data-staff-edit="',
            escapeHtml(staff.staffId),
            '">Edit</button></div></td></tr>'
        ].join("");
    }).join("");

    target.querySelectorAll("[data-staff-view]").forEach(function (button) {
        button.addEventListener("click", function () {
            selectedStaffId = Number(button.getAttribute("data-staff-view"));
            void loadStaffDetail(selectedStaffId);
        });
    });

    target.querySelectorAll("[data-staff-edit]").forEach(function (button) {
        button.addEventListener("click", function () {
            const staffId = Number(button.getAttribute("data-staff-edit"));
            const staff = allStaff.find(function (item) {
                return item.staffId === staffId;
            });
            openStaffModal(staff);
        });
    });
}

async function deleteStaffRecord(staff) {
    if (!staff || !window.confirm("Delete " + staffName(staff) + "? This will remove the staff profile.")) {
        return;
    }

    try {
        await apiRequest("/api/staff/" + staff.staffId, { method: "DELETE" });
        await loadPageData();
    } catch (error) {
        const panel = document.getElementById("staff-detail");
        if (panel) {
            panel.innerHTML = renderErrorState(error.message);
        }
    }
}

async function loadStaffDetail(staffId) {
    const panel = document.getElementById("staff-detail");
    panel.innerHTML = '<div class="loading-state">Loading staff details...</div>';

    try {
        const staff = await apiRequest("/api/staff/" + staffId);
        const linkInfo = getStaffLinkInfo(staff);

        panel.innerHTML = [
            '<div class="toolbar"><div><span class="section-kicker">Operations profile</span><h4 class="page-panel-title">',
            escapeHtml(staffName(staff)),
            '</h4><p class="muted">',
            escapeHtml(staff.staffCode || "Code pending"),
            " · ",
            escapeHtml(staff.role || "--"),
            " · ",
            escapeHtml(staff.department || "--"),
            '</p></div><div class="button-row"><button class="button-secondary" type="button" id="edit-selected-staff">Edit</button><button class="button-danger" type="button" id="delete-selected-staff">Delete</button></div></div>',
            '<div class="mini-grid">',
            renderMiniCard({
                title: "College ID",
                value: staff.staffCode || "--",
                note: "Used for staff login and self-registration.",
                iconName: "dashboard"
            }),
            renderMiniCard({
                title: "Staff Role",
                value: staff.role || "--",
                note: "Operational responsibility stored on the staff record.",
                iconName: "users"
            }),
            renderMiniCard({
                title: "Account Link",
                value: linkInfo.label,
                note: linkInfo.description,
                status: linkInfo.label,
                iconName: "award"
            }),
            renderMiniCard({
                title: "Salary",
                value: staff.salary ? formatCurrency(staff.salary) : "--",
                note: "Current staff compensation field.",
                iconName: "wallet"
            }),
            "</div>",
            '<div class="detail-grid"><div class="detail-pair"><span>Date of Birth</span><strong>',
            escapeHtml(formatDate(staff.dob)),
            '</strong></div><div class="detail-pair"><span>Hire Date</span><strong>',
            escapeHtml(formatDate(staff.hireDate)),
            '</strong></div><div class="detail-pair"><span>Gender</span><strong>',
            escapeHtml(staff.gender || "--"),
            '</strong></div><div class="detail-pair"><span>Phone</span><strong>',
            escapeHtml(staff.phoneNumber || "--"),
            '</strong></div><div class="detail-pair"><span>Email</span><strong>',
            escapeHtml(staff.email || "--"),
            '</strong></div><div class="detail-pair"><span>Department</span><strong>',
            escapeHtml(staff.department || "--"),
            '</strong></div><div class="detail-pair"><span>Staff Role</span><strong>',
            escapeHtml(staff.role || "--"),
            '</strong></div><div class="detail-pair"><span>Address</span><strong>',
            escapeHtml(staff.address || "--"),
            "</strong></div></div>",
            '<div class="detail-section"><span class="section-kicker">Registration readiness</span><div class="list-stack">',
            renderListCard({
                title: linkInfo.label,
                description: linkInfo.description,
                status: linkInfo.label,
                iconName: "dashboard"
            }),
            renderListCard({
                title: "Role-driven access",
                description: "Staff continues to use the admin shell workspace in v1.",
                status: "Shared Shell",
                iconName: "users"
            }),
            "</div></div>"
        ].join("");

        document.getElementById("edit-selected-staff").addEventListener("click", function () {
            openStaffModal(staff);
        });
        document.getElementById("delete-selected-staff").addEventListener("click", function () {
            void deleteStaffRecord(staff);
        });
    } catch (error) {
        panel.innerHTML = renderErrorState(error.message);
    }
}

function openStaffModal(staff = null) {
    openModal({
        title: staff ? "Edit Staff Member" : "Add Staff Member",
        description: staff
            ? "Update staff identity fields and role metadata."
            : "Create a staff record that can later be activated by self-registration.",
        wide: true,
        body: [
            '<form id="staff-form" class="field-grid">',
            renderFormGrid([
                { name: "staffCode", label: "Staff Code", value: staff?.staffCode || "", required: true, placeholder: "STF-00001" },
                { name: "firstName", label: "First Name", value: staff?.firstName || "", required: true },
                { name: "lastName", label: "Last Name", value: staff?.lastName || "", required: true },
                { name: "dob", label: "Date of Birth", type: "date", value: staff?.dob || "", required: true },
                { name: "gender", label: "Gender", type: "select", value: staff?.gender || "", required: true, options: ["", "Male", "Female", "Other"] },
                { name: "phoneNumber", label: "Contact Number", value: staff?.phoneNumber || "", required: true },
                { name: "email", label: "Email", type: "email", value: staff?.email || "", required: true },
                { name: "hireDate", label: "Hire Date", type: "date", value: staff?.hireDate || "", required: true },
                { name: "role", label: "Staff Role", type: "select", value: staff?.role || "", required: true, options: ["", "Administration", "Librarian", "Clerk", "Lab Assistant", "Maintenance", "Security", "Other"] },
                { name: "department", label: "Department", value: staff?.department || "" },
                { name: "salary", label: "Salary", type: "number", value: staff?.salary || "", step: "0.01" },
                { name: "address", label: "Address", type: "textarea", value: staff?.address || "", full: true, rows: 3 }
            ]),
            '<div id="staff-form-status" class="status-banner info compact">Submit to save the staff profile.</div>',
            '<div class="button-row"><button class="button" type="submit">',
            staff ? "Save Staff Member" : "Create Staff Member",
            '</button><button class="button-quiet" type="button" id="cancel-staff-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-staff-form").addEventListener("click", closeModal);
            document.getElementById("staff-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("staff-form-status");
                status.textContent = staff ? "Saving staff profile..." : "Creating staff profile...";
                status.className = "status-banner info compact";

                try {
                    const values = serializeForm(event.currentTarget);
                    const payload = getStaffPayload(values);
                    const saved = staff
                        ? await apiRequest("/api/staff/" + staff.staffId, { method: "PUT", body: payload })
                        : await apiRequest("/api/staff", { method: "POST", body: payload });

                    status.textContent = "Staff profile saved successfully.";
                    status.className = "status-banner success compact";
                    await loadPageData(saved.staffId);
                    closeModal();
                } catch (error) {
                    status.textContent = error.message;
                    status.className = "status-banner error compact";
                }
            });
        }
    });
}

function renderLayout() {
    const readyToRegister = allStaff.filter(function (staff) {
        return String(staff.linkInfo?.label || "").toLowerCase().includes("ready");
    }).length;

    pageRoot.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">Staff management</span><h3>Operations roster and identity records</h3><p>Manage staff codes, dates of birth, department details, and the account linkage needed for self-registration.</p></div><div class="toolbar-actions"><button class="button" type="button" id="add-staff-button">Add Staff</button><a class="button-secondary" href="',
        buildHref("admin/dashboard.html"),
        '">Dashboard</a><a class="button-secondary" href="',
        buildHref("admin/students.html"),
        '">Students</a></div></section>',
        '<section class="stats-grid">',
        renderStatCard({ label: "Staff Members", value: formatNumber(allStaff.length), note: "Operational profiles currently loaded.", iconName: "users" }),
        renderStatCard({ label: "Departments", value: formatNumber(Array.from(new Set(allStaff.map(function (staff) { return staff.department || ""; }).filter(Boolean))).length), note: "Distinct departments across the staff roster.", iconName: "book", accent: "info" }),
        renderStatCard({ label: "Role Types", value: formatNumber(Array.from(new Set(allStaff.map(function (staff) { return staff.role || ""; }).filter(Boolean))).length), note: "Different staff role categories present.", iconName: "award", accent: "success" }),
        renderStatCard({ label: "Registration Ready", value: canViewUserLinks() ? formatNumber(readyToRegister) : "Admin View", note: canViewUserLinks() ? "Staff profiles without accounts can self-register." : "Linked account visibility is shown to admins.", iconName: "dashboard", accent: "warning" }),
        '</section><section class="page-panel filter-panel"><div class="toolbar"><div><span class="section-kicker">Filters</span><h4 class="page-panel-title">Roster controls</h4></div><span class="tag">Search + role</span></div><div class="field-grid two"><div class="field"><label for="staff-search">Search staff</label><input id="staff-search" type="search" placeholder="Search by name, code, role, email, or department"></div><div class="field"><label for="staff-role-filter">Staff Role</label><select id="staff-role-filter"></select></div></div></section>',
        '<section class="split-layout"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Operations roster</span><h4 class="page-panel-title">Staff members</h4></div><span class="tag">',
        escapeHtml(formatNumber(allStaff.length)),
        ' total</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Staff Member</th><th>Role</th><th>Department</th><th>Hire Date</th><th>Account</th><th>Email</th><th>Action</th></tr></thead><tbody id="staff-table"></tbody></table></div></article><aside class="detail-panel" id="staff-detail">',
        renderEmptyState("Select a staff member to review profile details and account readiness."),
        "</aside></section>"
    ].join("");

    document.getElementById("add-staff-button").addEventListener("click", function () {
        openStaffModal();
    });
    document.getElementById("staff-search").addEventListener("input", applyFilters);
    document.getElementById("staff-role-filter").addEventListener("change", applyFilters);
    renderRoleFilter();
    applyFilters();
}

async function loadPageData(preferredStaffId = null) {
    const requests = [
        apiRequest("/api/staff")
    ];

    if (canViewUserLinks()) {
        requests.push(apiRequest("/api/users", { query: { role: "Staff" } }));
    }

    const [staffMembers, users = []] = await Promise.all(requests);
    userLinkMaps = buildUserLinkMaps(users);
    allStaff = asArray(staffMembers).map(transformStaff);
    filteredStaff = allStaff;
    selectedStaffId = preferredStaffId || selectedStaffId || null;
    if (!allStaff.some(function (staff) { return staff.staffId === selectedStaffId; })) {
        selectedStaffId = allStaff[0] ? allStaff[0].staffId : null;
    }

    renderLayout();
    if (selectedStaffId) {
        await loadStaffDetail(selectedStaffId);
    }

    updateShellNotifications([
        {
            title: "Staff roster loaded",
            description: formatNumber(allStaff.length) + " staff profiles are visible in the live table."
        },
        {
            title: "Identity fields ready",
            description: "Staff codes and dates of birth can be maintained from the profile form."
        },
        {
            title: "Shared shell access",
            description: "Staff continues to use the admin dashboard and operations shell in v1."
        }
    ]);

    registerAssistantContext({
        pageTitle: "staff management",
        summary: [
            formatNumber(allStaff.length) + " staff profiles are loaded in the roster.",
            "Staff codes, dates of birth, and role metadata can be updated from the modal form.",
            "Selecting a staff member shows account-link readiness and operational profile details."
        ],
        suggestions: [
            "Summarize the staff roster",
            "How many staff members are loaded?",
            "Which staff profiles can self-register?",
            "What role types are present?"
        ],
        metrics: {
            students: formatNumber(allStaff.length),
            studentNote: "Use the role filter to narrow the staff roster quickly."
        }
    });
}

async function init() {
    session = requireSession(["Admin", "Staff"]);
    if (!session) {
        return;
    }

    pageRoot = mountAppShell({
        session,
        currentKey: "staff",
        workspaceLabel: "Staff Center",
        brandTitle: "Operations Roster",
        brandCopy: "Staff profiles, departments, and registration-readiness controls in one admin view.",
        title: "Staff Management",
        subtitle: "Operations profiles, identity fields, and account linkage",
        searchPlaceholder: "Search staff or departments",
        quickActions: [
            { label: "Add Staff", action: "create-staff", iconName: "plus", variant: "button" },
            { label: "Dashboard", href: buildHref("admin/dashboard.html"), iconName: "dashboard", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading staff", description: "Fetching staff profiles and account-link metadata." }
        ]
    });

    pageRoot.innerHTML = '<div class="loading-state">Loading staff records...</div>';

    try {
        await loadPageData();
        const quickAction = document.querySelector('[data-quick-action="create-staff"]');
        if (quickAction) {
            quickAction.addEventListener("click", function () {
                openStaffModal();
            });
        }
    } catch (error) {
        pageRoot.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
