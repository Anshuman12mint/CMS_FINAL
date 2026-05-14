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
    requireSession,
    sortByDateDesc
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderMiniCard, renderStatCard } from "./components/card.js";
import { renderFormGrid, serializeForm } from "./components/form.js";
import { openModal, closeModal } from "./components/modal.js";
import { registerAssistantContext } from "./components/chatbot.js";

let session = null;
let pageRoot = null;
let allStudents = [];
let filteredStudents = [];
let allCourses = [];
let attendanceByStudent = new Map();
let feesByStudent = new Map();
let selectedStudentId = null;
let userLinkMaps = buildUserLinkMaps([]);

function canViewUserLinks() {
    return String(session?.role || "").toUpperCase() === "ADMIN";
}

function getStudentName(student) {
    return [student.firstName, student.lastName].filter(Boolean).join(" ") || "Unnamed student";
}

function getStudentLinkInfo(student) {
    if (!canViewUserLinks()) {
        return {
            label: "Admin View",
            description: "Linked account visibility is available to admins.",
            tone: "info"
        };
    }

    const linkedUser = getLinkedUserForProfile(userLinkMaps, "Student", student.studentId);
    return getProfileLinkState(linkedUser);
}

function computeAttendanceLabel(records) {
    const total = records.length;
    if (!total) {
        return "No records";
    }
    const present = records.filter(function (item) {
        return String(item.status || "").toLowerCase() === "present";
    }).length;
    return Math.round((present / total) * 100) + "% Present";
}

function computeFeeLabel(fees) {
    const pending = fees.filter(function (item) {
        return String(item.status || "").toLowerCase() === "pending";
    });
    if (!pending.length) {
        return "Paid";
    }
    return formatCurrency(pending.reduce(function (sum, fee) {
        return sum + Number(fee.amount || 0);
    }, 0)) + " Pending";
}

function refreshStudentIndexes(attendance, fees) {
    attendanceByStudent = new Map();
    asArray(attendance).forEach(function (record) {
        const list = attendanceByStudent.get(record.studentId) || [];
        list.push(record);
        attendanceByStudent.set(record.studentId, list);
    });

    feesByStudent = new Map();
    asArray(fees).forEach(function (fee) {
        const list = feesByStudent.get(fee.studentId) || [];
        list.push(fee);
        feesByStudent.set(fee.studentId, list);
    });
}

function transformStudent(student) {
    return {
        ...student,
        attendanceLabel: computeAttendanceLabel(attendanceByStudent.get(student.studentId) || []),
        feeLabel: computeFeeLabel(feesByStudent.get(student.studentId) || []),
        linkInfo: getStudentLinkInfo(student)
    };
}

function getStudentPayload(values) {
    return {
        studentCode: values.studentCode || null,
        firstName: values.firstName || null,
        lastName: values.lastName || null,
        dob: values.dob || null,
        gender: values.gender || null,
        phoneNumber: values.phoneNumber || null,
        email: values.email || null,
        courseCode: values.courseCode || null,
        admissionDate: values.admissionDate || null,
        address: values.address || null,
        guardianName: values.guardianName || null,
        guardianContact: values.guardianContact || null,
        bloodGroup: values.bloodGroup || null
    };
}

function bindFilters() {
    document.getElementById("student-search").addEventListener("input", applyFilters);
    document.getElementById("course-filter").addEventListener("change", applyFilters);
}

function renderFilters() {
    const courseFilter = document.getElementById("course-filter");
    courseFilter.innerHTML = '<option value="">All Courses</option>' + allCourses.map(function (course) {
        return '<option value="' + escapeHtml(course.courseCode) + '">' + escapeHtml(course.courseCode + " - " + (course.courseName || "")) + "</option>";
    }).join("");
}

function applyFilters() {
    const searchValue = document.getElementById("student-search").value.trim().toLowerCase();
    const courseValue = document.getElementById("course-filter").value;

    filteredStudents = allStudents.filter(function (student) {
        const haystack = [
            getStudentName(student),
            student.studentCode,
            student.studentId,
            student.email,
            student.phoneNumber,
            student.guardianName,
            student.courseCode
        ].join(" ").toLowerCase();
        const matchesSearch = !searchValue || haystack.includes(searchValue);
        const matchesCourse = !courseValue || student.courseCode === courseValue;
        return matchesSearch && matchesCourse;
    });

    renderStudentTable();
}

function renderStudentTable() {
    const target = document.getElementById("students-table");

    if (!filteredStudents.length) {
        target.innerHTML = '<tr><td colspan="8">' + renderEmptyState("No students match the current filters.") + "</td></tr>";
        return;
    }

    target.innerHTML = filteredStudents.map(function (student) {
        return [
            '<tr><td><strong>',
            escapeHtml(getStudentName(student)),
            '</strong><br><span class="muted">',
            escapeHtml(student.studentCode || "Code pending"),
            " · Student ",
            escapeHtml(student.studentId),
            '</span></td><td>',
            escapeHtml(student.courseCode || "--"),
            '</td><td>',
            escapeHtml(student.phoneNumber || student.guardianContact || "--"),
            '</td><td>',
            escapeHtml(formatDate(student.admissionDate)),
            '</td><td>',
            renderStatusBadge(student.feeLabel),
            '</td><td>',
            renderStatusBadge(student.attendanceLabel),
            '</td><td><div class="list-stack tight-stack"><div>',
            renderStatusBadge(student.linkInfo.label),
            '</div><span class="muted">',
            escapeHtml(student.linkInfo.description),
            '</span></div></td><td><div class="button-row"><button class="button-secondary compact-button" type="button" data-student-view="',
            escapeHtml(student.studentId),
            '">View</button><button class="button-quiet compact-button" type="button" data-student-edit="',
            escapeHtml(student.studentId),
            '">Edit</button></div></td></tr>'
        ].join("");
    }).join("");

    target.querySelectorAll("[data-student-view]").forEach(function (button) {
        button.addEventListener("click", function () {
            selectedStudentId = Number(button.getAttribute("data-student-view"));
            void loadStudentDetail(selectedStudentId);
        });
    });

    target.querySelectorAll("[data-student-edit]").forEach(function (button) {
        button.addEventListener("click", function () {
            const studentId = Number(button.getAttribute("data-student-edit"));
            const student = allStudents.find(function (item) {
                return item.studentId === studentId;
            });
            openStudentModal(student);
        });
    });
}

function renderCollection(items, mapper, emptyMessage) {
    if (!items.length) {
        return renderEmptyState(emptyMessage);
    }
    return items.map(mapper).join("");
}

async function loadStudentDetail(studentId) {
    const panel = document.getElementById("student-detail");
    panel.innerHTML = '<div class="loading-state">Loading student details...</div>';

    try {
        const [student, attendance, fees, marks] = await Promise.all([
            apiRequest("/api/students/" + studentId),
            apiRequest("/api/attendance?studentId=" + studentId),
            apiRequest("/api/fees?studentId=" + studentId),
            apiRequest("/api/marks?studentId=" + studentId)
        ]);

        const linkInfo = getStudentLinkInfo(student);
        const pendingFees = asArray(fees).filter(function (fee) {
            return String(fee.status || "").toLowerCase() === "pending";
        });

        panel.innerHTML = [
            '<div class="toolbar"><div><span class="section-kicker">Admission form</span><h4 class="page-panel-title">',
            escapeHtml(getStudentName(student)),
            '</h4><p class="muted">',
            escapeHtml(student.studentCode || "Code pending"),
            " · ",
            escapeHtml(student.courseCode || "--"),
            " · ",
            escapeHtml(student.email || "--"),
            '</p></div><button class="button-secondary" type="button" id="edit-selected-student">Edit</button></div>',
            '<div class="mini-grid">',
            renderMiniCard({
                title: "College ID",
                value: student.studentCode || "--",
                note: "Used for login and self-registration matching.",
                iconName: "users"
            }),
            renderMiniCard({
                title: "Account Link",
                value: linkInfo.label,
                note: linkInfo.description,
                status: linkInfo.label,
                iconName: "dashboard"
            }),
            renderMiniCard({
                title: "Attendance",
                value: computeAttendanceLabel(asArray(attendance)),
                note: formatNumber(asArray(attendance).length) + " visible entries",
                iconName: "calendar"
            }),
            renderMiniCard({
                title: "Pending Fees",
                value: computeFeeLabel(asArray(fees)),
                note: formatNumber(pendingFees.length) + " records need action",
                iconName: "wallet"
            }),
            "</div>",
            '<div class="detail-grid"><div class="detail-pair"><span>Date of Birth</span><strong>',
            escapeHtml(formatDate(student.dob)),
            '</strong></div><div class="detail-pair"><span>Gender</span><strong>',
            escapeHtml(student.gender || "--"),
            '</strong></div><div class="detail-pair"><span>Phone</span><strong>',
            escapeHtml(student.phoneNumber || "--"),
            '</strong></div><div class="detail-pair"><span>Admission Date</span><strong>',
            escapeHtml(formatDate(student.admissionDate)),
            '</strong></div><div class="detail-pair"><span>Guardian</span><strong>',
            escapeHtml(student.guardianName || "--"),
            '</strong></div><div class="detail-pair"><span>Guardian Contact</span><strong>',
            escapeHtml(student.guardianContact || "--"),
            '</strong></div><div class="detail-pair"><span>Email</span><strong>',
            escapeHtml(student.email || "--"),
            '</strong></div><div class="detail-pair"><span>Address</span><strong>',
            escapeHtml(student.address || "--"),
            "</strong></div></div>",
            '<div class="detail-section"><span class="section-kicker">Recent attendance</span>',
            renderCollection(sortByDateDesc(attendance, "date").slice(0, 4), function (entry) {
                return '<div class="detail-line"><strong>' + escapeHtml(formatDate(entry.date)) + '</strong><span>' + renderStatusBadge(entry.status) + "</span></div>";
            }, "No attendance entries yet."),
            '</div><div class="detail-section"><span class="section-kicker">Recent fees</span>',
            renderCollection(sortByDateDesc(fees, "dueDate").slice(0, 4), function (fee) {
                return '<div class="detail-line"><strong>' + escapeHtml(formatCurrency(fee.amount)) + '</strong><span>' + renderStatusBadge(fee.status) + " due " + escapeHtml(formatDate(fee.dueDate)) + "</span></div>";
            }, "No fee records yet."),
            '</div><div class="detail-section"><span class="section-kicker">Recent marks</span>',
            renderCollection(sortByDateDesc(marks, "examDate").slice(0, 4), function (mark) {
                return '<div class="detail-line"><strong>' + escapeHtml(mark.examType || "Assessment") + '</strong><span>' + escapeHtml(mark.grade || "--") + " | " + escapeHtml(mark.marksObtained || "--") + "/" + escapeHtml(mark.maxMarks || "--") + "</span></div>";
            }, "No marks recorded yet."),
            "</div>"
        ].join("");

        document.getElementById("edit-selected-student").addEventListener("click", function () {
            openStudentModal(student);
        });
    } catch (error) {
        panel.innerHTML = renderErrorState(error.message);
    }
}

function openStudentModal(student = null) {
    const title = student ? "Edit Student" : "Add Student";
    const description = student
        ? "Update the student admission profile and the login-ready identity fields."
        : "Create a new student profile that can later be linked through self-registration.";

    openModal({
        title,
        description,
        wide: true,
        body: [
            '<form id="student-form" class="field-grid">',
            renderFormGrid([
                { name: "studentCode", label: "Student Code", value: student?.studentCode || "", required: true, placeholder: "STU-00001" },
                { name: "firstName", label: "First Name", value: student?.firstName || "", required: true },
                { name: "lastName", label: "Last Name", value: student?.lastName || "", required: true },
                { name: "dob", label: "Date of Birth", type: "date", value: student?.dob || "", required: true },
                { name: "gender", label: "Gender", type: "select", value: student?.gender || "", required: true, options: ["", "Male", "Female", "Other"] },
                { name: "phoneNumber", label: "Contact Number", value: student?.phoneNumber || "", required: true },
                { name: "email", label: "Email", type: "email", value: student?.email || "", required: true },
                { name: "courseCode", label: "Course", type: "select", value: student?.courseCode || "", required: true, options: [{ value: "", label: "Select course" }].concat(allCourses.map(function (course) { return { value: course.courseCode, label: course.courseCode + " - " + (course.courseName || "") }; })) },
                { name: "admissionDate", label: "Admission Date", type: "date", value: student?.admissionDate || "", required: true },
                { name: "guardianName", label: "Guardian Name", value: student?.guardianName || "" },
                { name: "guardianContact", label: "Guardian Contact", value: student?.guardianContact || "" },
                { name: "bloodGroup", label: "Blood Group", type: "select", value: student?.bloodGroup || "", options: ["", "A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"] },
                { name: "address", label: "Address", type: "textarea", value: student?.address || "", full: true, rows: 3 }
            ]),
            '<div id="student-form-status" class="status-banner info compact">Submit to save changes to the backend.</div>',
            '<div class="button-row"><button class="button" type="submit">',
            student ? "Save Changes" : "Create Student",
            '</button><button class="button-quiet" type="button" id="cancel-student-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-student-form").addEventListener("click", closeModal);
            document.getElementById("student-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("student-form-status");
                status.textContent = student ? "Saving student profile..." : "Creating student profile...";
                status.className = "status-banner info compact";

                try {
                    const values = serializeForm(event.currentTarget);
                    const payload = getStudentPayload(values);
                    const saved = student
                        ? await apiRequest("/api/students/" + student.studentId, { method: "PUT", body: payload })
                        : await apiRequest("/api/students", { method: "POST", body: payload });

                    status.textContent = "Student saved successfully.";
                    status.className = "status-banner success compact";
                    await loadPageData(saved.studentId);
                    closeModal();
                } catch (error) {
                    status.textContent = error.message;
                    status.className = "status-banner error compact";
                }
            });
        }
    });
}

function totalAttendanceSummary() {
    const attendance = asArray([...attendanceByStudent.values()].flat());
    if (!attendance.length) {
        return "No attendance records";
    }
    const present = attendance.filter(function (record) {
        return String(record.status || "").toLowerCase() === "present";
    }).length;
    return Math.round((present / attendance.length) * 100) + "% present overall";
}

function registrationReadyCount() {
    return allStudents.filter(function (student) {
        return String(student.linkInfo?.label || "").toLowerCase().includes("ready");
    }).length;
}

function renderLayout() {
    const studentCount = allStudents.length;
    const pendingAmount = asArray([...feesByStudent.values()].flat()).filter(function (fee) {
        return String(fee.status || "").toLowerCase() === "pending";
    }).reduce(function (sum, fee) {
        return sum + Number(fee.amount || 0);
    }, 0);
    const presentRateCount = asArray([...attendanceByStudent.values()].flat()).filter(function (record) {
        return String(record.status || "").toLowerCase() === "present";
    }).length;
    const totalAttendance = asArray([...attendanceByStudent.values()].flat()).length;

    pageRoot.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">Student management</span><h3>Admissions and student records</h3><p>Search, filter, review linked academic and finance signals, and maintain the student codes used for self-registration.</p></div><div class="toolbar-actions"><button class="button" type="button" id="add-student-button">Add Student</button><a class="button-secondary" href="',
        buildHref("admin/teachers.html"),
        '">Teachers</a><a class="button-secondary" href="',
        buildHref("admin/staff.html"),
        '">Staff</a></div></section>',
        '<section class="stats-grid">',
        renderStatCard({
            label: "Students",
            value: formatNumber(studentCount),
            note: "Profiles ready for academic and finance workflows.",
            iconName: "users"
        }),
        renderStatCard({
            label: "Courses",
            value: formatNumber(allCourses.length),
            note: "Programs available for student assignment.",
            iconName: "book",
            accent: "info"
        }),
        renderStatCard({
            label: "Pending Fees",
            value: formatCurrency(pendingAmount),
            note: "Outstanding amount linked to the current roster.",
            iconName: "wallet",
            accent: "warning"
        }),
        renderStatCard({
            label: "Registration Ready",
            value: canViewUserLinks() ? formatNumber(registrationReadyCount()) : "Admin View",
            note: canViewUserLinks() ? "Profiles without linked accounts can self-register." : "Account-link visibility is shown to admins.",
            iconName: "dashboard",
            accent: "success"
        }),
        '</section><section class="page-panel filter-panel"><div class="toolbar"><div><span class="section-kicker">Filters</span><h4 class="page-panel-title">Roster controls</h4></div><span class="tag">Search + filters</span></div><div class="field-grid two"><div class="field"><label for="student-search">Search students</label><input id="student-search" type="search" placeholder="Search by name, college ID, email, guardian, or phone"></div><div class="field"><label for="course-filter">Course</label><select id="course-filter"></select></div></div></section>',
        '<section class="split-layout"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Roster</span><h4 class="page-panel-title">Active students</h4></div><span class="tag">',
        escapeHtml(formatNumber(studentCount)),
        ' total</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Student</th><th>Course</th><th>Contact</th><th>Admission</th><th>Fees</th><th>Attendance</th><th>Account</th><th>Action</th></tr></thead><tbody id="students-table"></tbody></table></div></article><aside class="detail-panel" id="student-detail">',
        renderEmptyState("Select a student to review profile, attendance, fees, marks, and account readiness."),
        "</aside></section>"
    ].join("");

    document.getElementById("add-student-button").addEventListener("click", function () {
        openStudentModal();
    });

    const quickAction = document.querySelector('[data-quick-action="create-student"]');
    if (quickAction) {
        quickAction.addEventListener("click", function () {
            openStudentModal();
        });
    }

    renderFilters();
    bindFilters();
    applyFilters();
}

async function loadPageData(preferredStudentId = null) {
    const requests = [
        fetchPagedCollection("/api/students/page", { sortDir: "desc" }),
        apiRequest("/api/courses"),
        fetchPagedCollection("/api/attendance/page", { sortDir: "desc" }),
        fetchPagedCollection("/api/fees/page", { sortDir: "desc" })
    ];

    if (canViewUserLinks()) {
        requests.push(apiRequest("/api/users", { query: { role: "Student" } }));
    }

    const [students, courses, attendance, fees, users = []] = await Promise.all(requests);

    userLinkMaps = buildUserLinkMaps(users);
    refreshStudentIndexes(attendance, fees);
    allCourses = asArray(courses);
    allStudents = asArray(students).map(transformStudent);
    selectedStudentId = preferredStudentId || selectedStudentId || (allStudents[0] ? allStudents[0].studentId : null);

    renderLayout();

    if (selectedStudentId) {
        await loadStudentDetail(selectedStudentId);
    }

    updateShellNotifications([
        {
            title: "Student roster loaded",
            description: formatNumber(allStudents.length) + " student profiles are available in the live table."
        },
        {
            title: "Registration fields ready",
            description: "Student codes and dates of birth are editable from the student profile form."
        },
        {
            title: "Linked detail view",
            description: "Attendance, fees, marks, and account readiness load alongside each profile."
        }
    ]);

    registerAssistantContext({
        pageTitle: "student management",
        summary: [
            "The roster currently contains " + formatNumber(allStudents.length) + " student profiles.",
            "Student codes and dates of birth can be maintained from the modal form for self-registration readiness.",
            "Selecting a student shows attendance, fee records, recent marks, and account link status."
        ],
        suggestions: [
            "Summarize the student roster",
            "How many students are loaded?",
            "How many profiles are ready to register?",
            "What is the pending fee exposure?"
        ],
        metrics: {
            students: formatNumber(allStudents.length),
            studentNote: "Use filters to narrow the roster quickly.",
            pendingFees: formatCurrency(asArray([...feesByStudent.values()].flat()).filter(function (fee) {
                return String(fee.status || "").toLowerCase() === "pending";
            }).reduce(function (sum, fee) {
                return sum + Number(fee.amount || 0);
            }, 0)),
            pendingFeeNote: "Pending exposure comes from student-linked fee records.",
            attendance: totalAttendanceSummary(),
            attendanceNote: "Detail view shows per-student attendance history.",
            courses: formatNumber(allCourses.length) + " courses available"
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
        currentKey: "students",
        workspaceLabel: "Student Center",
        brandTitle: "Admissions Hub",
        brandCopy: "Searchable student records, registration-ready identity fields, and linked academic plus finance detail.",
        title: "Student Management",
        subtitle: "Roster, detail, and form workflows wired to live backend endpoints",
        searchPlaceholder: "Search students or guardian records",
        quickActions: [
            { label: "Add Student", action: "create-student", iconName: "plus", variant: "button" },
            { label: "Meetings", href: buildHref("meetings.html"), iconName: "video", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading students", description: "Preparing roster, attendance, fees, marks, and forms." }
        ]
    });

    pageRoot.innerHTML = '<div class="loading-state">Loading student records...</div>';

    try {
        await loadPageData();
    } catch (error) {
        pageRoot.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
