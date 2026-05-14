import {
    apiRequest,
    asArray,
    buildHref,
    buildUserLinkMaps,
    escapeHtml,
    fetchPagedCollection,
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
import { renderFormGrid } from "./components/form.js";
import { openModal, closeModal } from "./components/modal.js";
import { registerAssistantContext } from "./components/chatbot.js";

let session = null;
let pageRoot = null;
let allTeachers = [];
let filteredTeachers = [];
let allCourses = [];
let allSubjects = [];
let selectedTeacherId = null;
let userLinkMaps = buildUserLinkMaps([]);

function canViewUserLinks() {
    return String(session?.role || "").toUpperCase() === "ADMIN";
}

function teacherName(teacher) {
    return [teacher.firstName, teacher.lastName].filter(Boolean).join(" ") || "Unnamed teacher";
}

function getTeacherLinkInfo(teacher) {
    if (!canViewUserLinks()) {
        return {
            label: "Admin View",
            description: "Linked account visibility is available to admins.",
            tone: "info"
        };
    }
    return getProfileLinkState(getLinkedUserForProfile(userLinkMaps, "Teacher", teacher.teacherId));
}

function getCourseLabel(courseCode) {
    const course = allCourses.find(function (item) {
        return item.courseCode === courseCode;
    });
    return course ? course.courseCode + " - " + (course.courseName || "") : courseCode;
}

function getSubjectLabel(subjectId) {
    const subject = allSubjects.find(function (item) {
        return Number(item.subjectId) === Number(subjectId);
    });
    return subject ? (subject.subjectName || subject.subjectCode || ("Subject " + subject.subjectId)) : ("Subject " + subjectId);
}

function transformTeacher(teacher) {
    return {
        ...teacher,
        linkInfo: getTeacherLinkInfo(teacher)
    };
}

function applyFilters() {
    const searchValue = document.getElementById("teacher-search").value.trim().toLowerCase();
    const departmentValue = document.getElementById("teacher-department-filter").value;

    filteredTeachers = allTeachers.filter(function (teacher) {
        const haystack = [
            teacherName(teacher),
            teacher.teacherCode,
            teacher.email,
            teacher.phoneNumber,
            teacher.department,
            teacher.qualification
        ].join(" ").toLowerCase();
        const matchesSearch = !searchValue || haystack.includes(searchValue);
        const matchesDepartment = !departmentValue || teacher.department === departmentValue;
        return matchesSearch && matchesDepartment;
    });

    renderTeacherTable();
}

function renderDepartmentFilter() {
    const departments = Array.from(new Set(allTeachers.map(function (teacher) {
        return teacher.department || "";
    }).filter(Boolean))).sort();

    document.getElementById("teacher-department-filter").innerHTML = '<option value="">All Departments</option>' + departments.map(function (department) {
        return '<option value="' + escapeHtml(department) + '">' + escapeHtml(department) + "</option>";
    }).join("");
}

function renderTeacherTable() {
    const target = document.getElementById("teachers-table");

    if (!filteredTeachers.length) {
        target.innerHTML = '<tr><td colspan="7">' + renderEmptyState("No teachers match the current filters.") + "</td></tr>";
        return;
    }

    target.innerHTML = filteredTeachers.map(function (teacher) {
        return [
            '<tr><td><strong>',
            escapeHtml(teacherName(teacher)),
            '</strong><br><span class="muted">',
            escapeHtml(teacher.teacherCode || "Code pending"),
            '</span></td><td>',
            escapeHtml(teacher.department || "--"),
            '</td><td>',
            escapeHtml(formatNumber(asArray(teacher.courseCodes).length)),
            ' courses · ',
            escapeHtml(formatNumber(asArray(teacher.subjectIds).length)),
            ' subjects</td><td>',
            escapeHtml(formatDate(teacher.hireDate)),
            '</td><td><div class="list-stack tight-stack"><div>',
            renderStatusBadge(teacher.linkInfo.label),
            '</div><span class="muted">',
            escapeHtml(teacher.linkInfo.description),
            '</span></div></td><td>',
            escapeHtml(teacher.email || "--"),
            '</td><td><div class="button-row"><button class="button-secondary compact-button" type="button" data-teacher-view="',
            escapeHtml(teacher.teacherId),
            '">View</button><button class="button-quiet compact-button" type="button" data-teacher-edit="',
            escapeHtml(teacher.teacherId),
            '">Edit</button></div></td></tr>'
        ].join("");
    }).join("");

    target.querySelectorAll("[data-teacher-view]").forEach(function (button) {
        button.addEventListener("click", function () {
            selectedTeacherId = Number(button.getAttribute("data-teacher-view"));
            void loadTeacherDetail(selectedTeacherId);
        });
    });

    target.querySelectorAll("[data-teacher-edit]").forEach(function (button) {
        button.addEventListener("click", function () {
            const teacherId = Number(button.getAttribute("data-teacher-edit"));
            const teacher = allTeachers.find(function (item) {
                return item.teacherId === teacherId;
            });
            openTeacherModal(teacher);
        });
    });
}

function renderSelectionChips(name, items, selectedValues, getValue, getLabel, emptyMessage) {
    if (!items.length) {
        return '<div class="empty-inline">' + escapeHtml(emptyMessage) + "</div>";
    }

    const selected = new Set(asArray(selectedValues).map(function (value) {
        return String(value);
    }));

    return '<div class="selection-grid">' + items.map(function (item) {
        const value = String(getValue(item));
        const checked = selected.has(value) ? " checked" : "";
        return '<label class="selection-chip"><input type="checkbox" name="' + escapeHtml(name) + '" value="' + escapeHtml(value) + '"' + checked + '><span>' + escapeHtml(getLabel(item)) + "</span></label>";
    }).join("") + "</div>";
}

function readTeacherForm(form) {
    const data = new FormData(form);
    return {
        teacherCode: String(data.get("teacherCode") || "").trim() || null,
        firstName: String(data.get("firstName") || "").trim() || null,
        lastName: String(data.get("lastName") || "").trim() || null,
        dob: String(data.get("dob") || "").trim() || null,
        gender: String(data.get("gender") || "").trim() || null,
        phoneNumber: String(data.get("phoneNumber") || "").trim() || null,
        email: String(data.get("email") || "").trim() || null,
        hireDate: String(data.get("hireDate") || "").trim() || null,
        department: String(data.get("department") || "").trim() || null,
        qualification: String(data.get("qualification") || "").trim() || null,
        salary: String(data.get("salary") || "").trim() || null,
        address: String(data.get("address") || "").trim() || null,
        courseCodes: data.getAll("courseCodes").map(function (value) { return String(value); }),
        subjectIds: data.getAll("subjectIds").map(function (value) { return Number(value); }).filter(Number.isFinite)
    };
}

async function deleteTeacher(teacher) {
    if (!teacher || !window.confirm("Delete " + teacherName(teacher) + "? This will remove the teacher profile.")) {
        return;
    }

    try {
        await apiRequest("/api/teachers/" + teacher.teacherId, { method: "DELETE" });
        await loadPageData();
    } catch (error) {
        const panel = document.getElementById("teacher-detail");
        if (panel) {
            panel.innerHTML = renderErrorState(error.message);
        }
    }
}

async function loadTeacherDetail(teacherId) {
    const panel = document.getElementById("teacher-detail");
    panel.innerHTML = '<div class="loading-state">Loading teacher details...</div>';

    try {
        const teacher = await apiRequest("/api/teachers/" + teacherId);
        const linkInfo = getTeacherLinkInfo(teacher);
        const assignedCourses = asArray(teacher.courseCodes);
        const assignedSubjects = asArray(teacher.subjectIds);

        panel.innerHTML = [
            '<div class="toolbar"><div><span class="section-kicker">Faculty profile</span><h4 class="page-panel-title">',
            escapeHtml(teacherName(teacher)),
            '</h4><p class="muted">',
            escapeHtml(teacher.teacherCode || "Code pending"),
            " · ",
            escapeHtml(teacher.department || "--"),
            " · ",
            escapeHtml(teacher.email || "--"),
            '</p></div><div class="button-row"><button class="button-secondary" type="button" id="edit-selected-teacher">Edit</button><button class="button-danger" type="button" id="delete-selected-teacher">Delete</button></div></div>',
            '<div class="mini-grid">',
            renderMiniCard({
                title: "College ID",
                value: teacher.teacherCode || "--",
                note: "Used for teacher login and self-registration.",
                iconName: "award"
            }),
            renderMiniCard({
                title: "Assignments",
                value: formatNumber(assignedCourses.length) + " / " + formatNumber(assignedSubjects.length),
                note: "Courses and subjects currently assigned.",
                iconName: "book"
            }),
            renderMiniCard({
                title: "Account Link",
                value: linkInfo.label,
                note: linkInfo.description,
                status: linkInfo.label,
                iconName: "dashboard"
            }),
            renderMiniCard({
                title: "Salary",
                value: teacher.salary ? formatCurrency(teacher.salary) : "--",
                note: "Current faculty compensation field.",
                iconName: "wallet"
            }),
            "</div>",
            '<div class="detail-grid"><div class="detail-pair"><span>Date of Birth</span><strong>',
            escapeHtml(formatDate(teacher.dob)),
            '</strong></div><div class="detail-pair"><span>Hire Date</span><strong>',
            escapeHtml(formatDate(teacher.hireDate)),
            '</strong></div><div class="detail-pair"><span>Gender</span><strong>',
            escapeHtml(teacher.gender || "--"),
            '</strong></div><div class="detail-pair"><span>Phone</span><strong>',
            escapeHtml(teacher.phoneNumber || "--"),
            '</strong></div><div class="detail-pair"><span>Email</span><strong>',
            escapeHtml(teacher.email || "--"),
            '</strong></div><div class="detail-pair"><span>Qualification</span><strong>',
            escapeHtml(teacher.qualification || "--"),
            '</strong></div><div class="detail-pair"><span>Department</span><strong>',
            escapeHtml(teacher.department || "--"),
            '</strong></div><div class="detail-pair"><span>Address</span><strong>',
            escapeHtml(teacher.address || "--"),
            "</strong></div></div>",
            '<div class="detail-section"><span class="section-kicker">Assigned courses</span><div class="list-stack">',
            (assignedCourses.length ? assignedCourses.map(function (courseCode) {
                return renderListCard({
                    title: getCourseLabel(courseCode),
                    description: "This teacher is assigned to the selected course.",
                    status: "Active",
                    iconName: "book"
                });
            }).join("") : renderEmptyState("No courses are assigned yet.")),
            '</div></div><div class="detail-section"><span class="section-kicker">Assigned subjects</span><div class="list-stack">',
            (assignedSubjects.length ? assignedSubjects.map(function (subjectId) {
                return renderListCard({
                    title: getSubjectLabel(subjectId),
                    description: "This subject is currently mapped to the teacher profile.",
                    status: "Mapped",
                    iconName: "award"
                });
            }).join("") : renderEmptyState("No subjects are assigned yet.")),
            "</div></div>"
        ].join("");

        document.getElementById("edit-selected-teacher").addEventListener("click", function () {
            openTeacherModal(teacher);
        });
        document.getElementById("delete-selected-teacher").addEventListener("click", function () {
            void deleteTeacher(teacher);
        });
    } catch (error) {
        panel.innerHTML = renderErrorState(error.message);
    }
}

function openTeacherModal(teacher = null) {
    openModal({
        title: teacher ? "Edit Teacher" : "Add Teacher",
        description: teacher
            ? "Update the teacher identity fields and academic assignments."
            : "Create a faculty record that can later be activated by self-registration.",
        wide: true,
        body: [
            '<form id="teacher-form" class="field-grid">',
            renderFormGrid([
                { name: "teacherCode", label: "Teacher Code", value: teacher?.teacherCode || "", required: true, placeholder: "TCH-00001" },
                { name: "firstName", label: "First Name", value: teacher?.firstName || "", required: true },
                { name: "lastName", label: "Last Name", value: teacher?.lastName || "", required: true },
                { name: "dob", label: "Date of Birth", type: "date", value: teacher?.dob || "", required: true },
                { name: "gender", label: "Gender", type: "select", value: teacher?.gender || "", required: true, options: ["", "Male", "Female", "Other"] },
                { name: "phoneNumber", label: "Contact Number", value: teacher?.phoneNumber || "", required: true },
                { name: "email", label: "Email", type: "email", value: teacher?.email || "", required: true },
                { name: "hireDate", label: "Hire Date", type: "date", value: teacher?.hireDate || "", required: true },
                { name: "department", label: "Department", value: teacher?.department || "" },
                { name: "qualification", label: "Qualification", value: teacher?.qualification || "" },
                { name: "salary", label: "Salary", type: "number", value: teacher?.salary || "", step: "0.01" },
                { name: "address", label: "Address", type: "textarea", value: teacher?.address || "", full: true, rows: 3 }
            ]),
            '<section class="selection-panel"><div class="toolbar"><div><span class="section-kicker">Course assignments</span><h4 class="page-panel-title">Assigned courses</h4></div><span class="tag">',
            escapeHtml(formatNumber(allCourses.length)),
            ' courses</span></div>',
            renderSelectionChips("courseCodes", allCourses, teacher?.courseCodes, function (course) { return course.courseCode; }, function (course) { return course.courseCode + " - " + (course.courseName || "Course"); }, "Create courses first from the academics module."),
            '</section><section class="selection-panel"><div class="toolbar"><div><span class="section-kicker">Subject assignments</span><h4 class="page-panel-title">Assigned subjects</h4></div><span class="tag">',
            escapeHtml(formatNumber(allSubjects.length)),
            ' subjects</span></div>',
            renderSelectionChips("subjectIds", allSubjects, teacher?.subjectIds, function (subject) { return subject.subjectId; }, function (subject) { return (subject.subjectName || subject.subjectCode || "Subject") + " · " + (subject.courseCode || "Open"); }, "Create subjects first from the academics module."),
            '</section><div id="teacher-form-status" class="status-banner info compact">Submit to save the teacher profile and assignments.</div><div class="button-row"><button class="button" type="submit">',
            teacher ? "Save Teacher" : "Create Teacher",
            '</button><button class="button-quiet" type="button" id="cancel-teacher-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-teacher-form").addEventListener("click", closeModal);
            document.getElementById("teacher-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("teacher-form-status");
                status.textContent = teacher ? "Saving teacher profile..." : "Creating teacher profile...";
                status.className = "status-banner info compact";

                try {
                    const payload = readTeacherForm(event.currentTarget);
                    const saved = teacher
                        ? await apiRequest("/api/teachers/" + teacher.teacherId, { method: "PUT", body: payload })
                        : await apiRequest("/api/teachers", { method: "POST", body: payload });

                    status.textContent = "Teacher saved successfully.";
                    status.className = "status-banner success compact";
                    await loadPageData(saved.teacherId);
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
    const readyToRegister = allTeachers.filter(function (teacher) {
        return String(teacher.linkInfo?.label || "").toLowerCase().includes("ready");
    }).length;

    pageRoot.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">Teacher management</span><h3>Faculty roster and assignments</h3><p>Manage teacher codes, dates of birth, course coverage, subject mapping, and account readiness from the browser UI.</p></div><div class="toolbar-actions"><button class="button" type="button" id="add-teacher-button">Add Teacher</button><a class="button-secondary" href="',
        buildHref("admin/academics.html"),
        '">Academics</a><a class="button-secondary" href="',
        buildHref("admin/students.html"),
        '">Students</a></div></section>',
        '<section class="stats-grid">',
        renderStatCard({ label: "Teachers", value: formatNumber(allTeachers.length), note: "Faculty profiles currently loaded.", iconName: "award" }),
        renderStatCard({ label: "Assigned Courses", value: formatNumber(allTeachers.reduce(function (sum, teacher) { return sum + asArray(teacher.courseCodes).length; }, 0)), note: "Course assignments across all teacher profiles.", iconName: "book", accent: "info" }),
        renderStatCard({ label: "Assigned Subjects", value: formatNumber(allTeachers.reduce(function (sum, teacher) { return sum + asArray(teacher.subjectIds).length; }, 0)), note: "Subject assignments across the faculty roster.", iconName: "users", accent: "success" }),
        renderStatCard({ label: "Registration Ready", value: canViewUserLinks() ? formatNumber(readyToRegister) : "Admin View", note: canViewUserLinks() ? "Teachers without accounts can self-register." : "Linked account visibility is shown to admins.", iconName: "dashboard", accent: "warning" }),
        '</section><section class="page-panel filter-panel"><div class="toolbar"><div><span class="section-kicker">Filters</span><h4 class="page-panel-title">Roster controls</h4></div><span class="tag">Search + department</span></div><div class="field-grid two"><div class="field"><label for="teacher-search">Search teachers</label><input id="teacher-search" type="search" placeholder="Search by name, code, email, department, or qualification"></div><div class="field"><label for="teacher-department-filter">Department</label><select id="teacher-department-filter"></select></div></div></section>',
        '<section class="split-layout"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Faculty roster</span><h4 class="page-panel-title">Teachers</h4></div><span class="tag">',
        escapeHtml(formatNumber(allTeachers.length)),
        ' total</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Teacher</th><th>Department</th><th>Assignments</th><th>Hire Date</th><th>Account</th><th>Email</th><th>Action</th></tr></thead><tbody id="teachers-table"></tbody></table></div></article><aside class="detail-panel" id="teacher-detail">',
        renderEmptyState("Select a teacher to review assignments, contact details, and account readiness."),
        "</aside></section>"
    ].join("");

    document.getElementById("add-teacher-button").addEventListener("click", function () {
        openTeacherModal();
    });
    document.getElementById("teacher-search").addEventListener("input", applyFilters);
    document.getElementById("teacher-department-filter").addEventListener("change", applyFilters);
    renderDepartmentFilter();
    applyFilters();
}

async function loadPageData(preferredTeacherId = null) {
    const requests = [
        fetchPagedCollection("/api/teachers/page", { sortDir: "asc" }),
        apiRequest("/api/courses"),
        apiRequest("/api/subjects")
    ];

    if (canViewUserLinks()) {
        requests.push(apiRequest("/api/users", { query: { role: "Teacher" } }));
    }

    const [teachers, courses, subjects, users = []] = await Promise.all(requests);
    userLinkMaps = buildUserLinkMaps(users);
    allCourses = asArray(courses);
    allSubjects = asArray(subjects);
    allTeachers = asArray(teachers).map(transformTeacher);
    filteredTeachers = allTeachers;
    selectedTeacherId = preferredTeacherId || selectedTeacherId || null;
    if (!allTeachers.some(function (teacher) { return teacher.teacherId === selectedTeacherId; })) {
        selectedTeacherId = allTeachers[0] ? allTeachers[0].teacherId : null;
    }

    renderLayout();
    if (selectedTeacherId) {
        await loadTeacherDetail(selectedTeacherId);
    }

    updateShellNotifications([
        {
            title: "Faculty roster loaded",
            description: formatNumber(allTeachers.length) + " teacher profiles are visible in the live table."
        },
        {
            title: "Identity fields ready",
            description: "Teacher codes and dates of birth can be maintained from the profile form."
        },
        {
            title: "Assignments included",
            description: "Course and subject mappings are editable alongside the teacher record."
        }
    ]);

    registerAssistantContext({
        pageTitle: "teacher management",
        summary: [
            formatNumber(allTeachers.length) + " teacher profiles are loaded in the roster.",
            "Teacher codes, dates of birth, and faculty assignments can be maintained from the modal form.",
            "Selecting a teacher shows account-link readiness together with course and subject mapping."
        ],
        suggestions: [
            "Summarize the teacher roster",
            "How many teachers are loaded?",
            "How many subject assignments do we have?",
            "Which teachers can self-register?"
        ],
        metrics: {
            teachers: formatNumber(allTeachers.length),
            teacherNote: "Filter by department to narrow the faculty roster.",
            courses: formatNumber(allCourses.length) + " courses available",
            courseNote: "Course and subject assignments are managed from the teacher form."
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
        currentKey: "teachers",
        workspaceLabel: "Teacher Center",
        brandTitle: "Faculty Roster",
        brandCopy: "Teacher profiles, assignments, and registration-readiness controls in one admin view.",
        title: "Teacher Management",
        subtitle: "Faculty identity, assignments, and account linkage",
        searchPlaceholder: "Search teachers or departments",
        quickActions: [
            { label: "Add Teacher", action: "create-teacher", iconName: "plus", variant: "button" },
            { label: "Academics", href: buildHref("admin/academics.html"), iconName: "book", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading teachers", description: "Fetching teacher profiles, courses, and subject assignments." }
        ]
    });

    pageRoot.innerHTML = '<div class="loading-state">Loading teacher records...</div>';

    try {
        await loadPageData();
        const quickAction = document.querySelector('[data-quick-action="create-teacher"]');
        if (quickAction) {
            quickAction.addEventListener("click", function () {
                openTeacherModal();
            });
        }
    } catch (error) {
        pageRoot.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
