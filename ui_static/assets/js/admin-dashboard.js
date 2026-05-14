import {
    apiRequest,
    asArray,
    buildHref,
    escapeHtml,
    fetchPagedCollection,
    formatCurrency,
    formatDate,
    formatDateTime,
    formatNumber,
    getMeetingsHref,
    renderEmptyState,
    renderErrorState,
    renderStatusBadge,
    requireSession
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderActivityFeed, renderListCard, renderStatCard } from "./components/card.js";
import { renderTableRow } from "./components/table.js";
import { registerAssistantContext } from "./components/chatbot.js";

function getStudentName(student) {
    return [student.firstName, student.lastName].filter(Boolean).join(" ") || "Student";
}

function renderBarChart(items, options = {}) {
    const maxValue = Math.max(...items.map(function (item) { return item.value; }), 1);
    const tone = options.tone || "default";

    if (!items.length) {
        return renderEmptyState(options.emptyMessage || "No data is available for this chart yet.");
    }

    return [
        '<div class="dashboard-chart"><div class="chart-bars">',
        items.map(function (item) {
            const width = Math.max(8, Math.round((item.value / maxValue) * 100));
            return [
                '<div class="chart-row"><div class="chart-head"><strong>',
                escapeHtml(item.label),
                "</strong><span class=\"muted\">",
                escapeHtml(item.displayValue || formatNumber(item.value)),
                '</span></div><div class="chart-track"><div class="chart-fill ',
                escapeHtml(tone),
                '" style="width:',
                escapeHtml(width),
                '%"></div></div></div>'
            ].join("");
        }).join(""),
        "</div></div>"
    ].join("");
}

function buildActivity(summary, attendance, meetings) {
    const entries = [];

    asArray(summary.recentAdmissions).slice(0, 3).forEach(function (student) {
        entries.push({
            title: getStudentName(student) + " joined " + (student.courseCode || "a course"),
            meta: formatDate(student.admissionDate),
            description: "Admission profile is active and available to operations.",
            status: "Admission"
        });
    });

    asArray(attendance).filter(function (record) {
        return String(record.status || "").toLowerCase() === "absent";
    }).slice(0, 2).forEach(function (record) {
        entries.push({
            title: "Absence recorded",
            meta: formatDate(record.date),
            description: "Student ID " + record.studentId + " was marked absent.",
            status: "Attention"
        });
    });

    asArray(meetings).slice(0, 2).forEach(function (meeting) {
        entries.push({
            title: meeting.title || "Meeting scheduled",
            meta: formatDateTime(meeting.scheduledStartAt),
            description: meeting.description || "Session ready for coordination.",
            status: meeting.status || "Scheduled"
        });
    });

    return entries.slice(0, 6);
}

function renderDashboard(root, payload) {
    const { summary, feeSummary, meetings, students, attendance, session } = payload;
    const courseDistribution = Object.entries(asArray(students).reduce(function (accumulator, student) {
        const key = student.courseCode || "Unassigned";
        accumulator[key] = (accumulator[key] || 0) + 1;
        return accumulator;
    }, {})).map(function (entry) {
        return { label: entry[0], value: entry[1] };
    }).sort(function (left, right) {
        return right.value - left.value;
    }).slice(0, 6);

    const paidAmount = Number(feeSummary.paidAmount || 0);
    const pendingAmount = Number(feeSummary.pendingAmount || 0);
    const feeDistribution = [
        { label: "Paid", value: paidAmount, displayValue: formatCurrency(paidAmount) },
        { label: "Pending", value: pendingAmount, displayValue: formatCurrency(pendingAmount) }
    ];

    const cards = [
        renderStatCard({
            label: "Students",
            value: formatNumber(summary.totalStudents),
            note: "Active records across admissions and profiles.",
            iconName: "users"
        }),
        renderStatCard({
            label: "Teachers",
            value: formatNumber(summary.totalTeachers),
            note: "Faculty members mapped into the system.",
            iconName: "award",
            accent: "info"
        }),
        renderStatCard({
            label: "Staff",
            value: formatNumber(summary.totalStaff),
            note: "Operational staff profiles available for shared admin workflows.",
            iconName: "dashboard",
            accent: "success"
        }),
        renderStatCard({
            label: "Courses",
            value: formatNumber(summary.totalCourses),
            note: "Programs currently available in academics.",
            iconName: "book",
            accent: "info"
        }),
        renderStatCard({
            label: "Pending Fees",
            value: formatCurrency(feeSummary.pendingAmount),
            note: formatNumber(feeSummary.pendingCount) + " records need follow-up.",
            iconName: "wallet",
            accent: "warning"
        }),
        renderStatCard({
            label: "Meetings",
            value: formatNumber(meetings.length),
            note: "Visible meeting rooms across the platform.",
            iconName: "video",
            accent: "info"
        }),
        renderStatCard({
            label: "Users",
            value: formatNumber(summary.totalUsers),
            note: "Authenticated accounts registered in CMS.",
            iconName: "dashboard",
            accent: "primary"
        })
    ].join("");

    const admissionsRows = asArray(summary.recentAdmissions).length ? asArray(summary.recentAdmissions).map(function (student) {
        return renderTableRow([
            "<strong>" + escapeHtml(getStudentName(student)) + "</strong><br><span class=\"muted\">" + escapeHtml(student.email || "--") + "</span>",
            escapeHtml(student.courseCode || "--"),
            escapeHtml(formatDate(student.admissionDate)),
            escapeHtml(student.guardianName || "--"),
            renderStatusBadge("Completed")
        ]);
    }).join("") : '<tr><td colspan="5">' + renderEmptyState("No recent admissions are available yet.") + "</td></tr>";

    const meetingCards = meetings.length ? meetings.slice(0, 4).map(function (meeting) {
        return renderListCard({
            title: meeting.title || "Untitled meeting",
            description: meeting.description || "Session ready for faculty, staff, or student participation.",
            meta: formatDateTime(meeting.scheduledStartAt),
            status: meeting.status,
            iconName: "video",
            actions: '<a class="inline-link" href="' + getMeetingsHref(meeting.meetingId) + '">Open room</a>'
        });
    }).join("") : renderEmptyState("No meetings are visible for this account.");

    const activityFeed = renderActivityFeed(buildActivity(summary, attendance, meetings));
    const absentCount = asArray(attendance).filter(function (record) {
        return String(record.status || "").toLowerCase() === "absent";
    }).length;

    root.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">',
        escapeHtml(session.role === "STAFF" ? "Staff Operations" : "Admin Overview"),
        '</span><h3>',
        escapeHtml(session.role === "STAFF" ? "Operational command center" : "Institution command center"),
        '</h3><p>This dashboard combines live metrics, roster readiness, finance watchlists, activity, and meetings in one shared SaaS-style workspace.</p></div><div class="toolbar-actions"><a class="button" href="',
        buildHref("admin/students.html"),
        '">Student Center</a><a class="button-secondary" href="',
        buildHref("admin/teachers.html"),
        '">Teachers</a><a class="button-secondary" href="',
        buildHref("admin/staff.html"),
        '">Staff</a><a class="button-secondary" href="',
        buildHref("admin/fees.html"),
        '">Fees</a><a class="button-secondary" href="',
        buildHref("meetings.html"),
        '">Meetings</a></div></section>',
        '<section class="stats-grid">',
        cards,
        "</section>",
        '<section class="panel-grid"><article class="page-panel"><div class="toolbar"><div><span class="section-kicker">Enrollment</span><h4 class="page-panel-title">Course distribution</h4></div><span class="tag">Live chart</span></div>',
        renderBarChart(courseDistribution, {
            emptyMessage: "Student course distribution appears here once student records exist."
        }),
        '</article><article class="page-panel"><div class="toolbar"><div><span class="section-kicker">Finance</span><h4 class="page-panel-title">Collection split</h4></div><span class="tag">Paid vs pending</span></div>',
        renderBarChart(feeDistribution, {
            tone: "success",
            emptyMessage: "Fee summary appears here once fee records exist."
        }),
        "</article></section>",
        '<section class="section-grid"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Admissions</span><h4 class="page-panel-title">Recent admissions</h4></div><a class="inline-link" href="',
        buildHref("admin/students.html"),
        '">Manage roster</a></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Student</th><th>Course</th><th>Admission</th><th>Guardian</th><th>Status</th></tr></thead><tbody>',
        admissionsRows,
        '</tbody></table></div></article><article class="page-panel"><span class="section-kicker">Recent activity</span><h4 class="page-panel-title">What changed most recently</h4>',
        activityFeed,
        "</article></section>",
        '<section class="panel-grid"><article class="page-panel"><div class="toolbar"><div><span class="section-kicker">Meetings</span><h4 class="page-panel-title">Upcoming and ongoing rooms</h4></div><a class="inline-link" href="',
        buildHref("chat.html"),
        '">Open chat workspace</a></div><div class="list-stack">',
        meetingCards,
        '</div></article><article class="page-panel"><span class="section-kicker">Watchlist</span><h4 class="page-panel-title">Operational follow-up</h4><div class="list-stack">',
        renderListCard({
            title: "Pending fee exposure",
            description: formatNumber(feeSummary.pendingCount) + " records remain pending, worth " + formatCurrency(feeSummary.pendingAmount) + ".",
            status: "Pending",
            iconName: "wallet",
            actions: '<a class="inline-link" href="' + buildHref("admin/fees.html") + '">Open fees</a>'
        }),
        renderListCard({
            title: "Attendance attention",
            description: formatNumber(absentCount) + " absences are visible in the current attendance feed.",
            status: absentCount ? "Review" : "Clear",
            iconName: "calendar",
            actions: '<a class="inline-link" href="' + buildHref("admin/attendance.html") + '">Open attendance</a>'
        }),
        renderListCard({
            title: "Assessment updates",
            description: "Marks and subjects are ready for result workflows and filtering.",
            status: "Ready",
            iconName: "award",
            actions: '<a class="inline-link" href="' + buildHref("admin/marks.html") + '">Open marks</a>'
        }),
        "</div></article></section>"
    ].join("");

    updateShellNotifications([
        {
            title: "Pending fees",
            description: formatCurrency(feeSummary.pendingAmount) + " is still outstanding across " + formatNumber(feeSummary.pendingCount) + " records."
        },
        {
            title: "Meetings visible",
            description: formatNumber(meetings.length) + " rooms are available from the meeting system."
        },
        {
            title: "Roster readiness",
            description: formatNumber(summary.totalTeachers) + " teachers and " + formatNumber(summary.totalStaff) + " staff profiles are now available for identity-linked workflows."
        },
        {
            title: "Assistant ready",
            description: "Ask the floating AI chatbot for summaries of this dashboard."
        }
    ]);

    registerAssistantContext({
        pageTitle: "the admin dashboard",
        summary: [
            "There are " + formatNumber(summary.totalStudents) + " students, " + formatNumber(summary.totalTeachers) + " teachers, and " + formatNumber(summary.totalStaff) + " staff members in the current view.",
            "Pending fees total " + formatCurrency(feeSummary.pendingAmount) + " across " + formatNumber(feeSummary.pendingCount) + " records.",
            formatNumber(meetings.length) + " meeting rooms are currently visible."
        ],
        suggestions: [
            "Summarize the dashboard",
            "How many pending fees do we have?",
            "What should operations review next?",
            "Open the student center"
        ],
        metrics: {
            students: formatNumber(summary.totalStudents),
            teachers: formatNumber(summary.totalTeachers),
            teacherNote: formatNumber(summary.totalStaff) + " staff profiles are available in the shared admin shell.",
            courses: formatNumber(summary.totalCourses) + " courses and " + formatNumber(summary.totalSubjects) + " subjects",
            pendingFees: formatCurrency(feeSummary.pendingAmount),
            pendingFeeNote: formatNumber(feeSummary.pendingCount) + " fee records are still pending.",
            meetings: formatNumber(meetings.length) + " rooms available",
            meetingNote: "Use Meetings or Chat for room activity."
        }
    });
}

async function init() {
    const session = requireSession(["Admin", "Staff"]);
    if (!session) {
        return;
    }

    const root = mountAppShell({
        session,
        currentKey: "dashboard",
        workspaceLabel: session.role === "STAFF" ? "Staff Workspace" : "Admin Workspace",
        brandTitle: session.role === "STAFF" ? "Operations Hub" : "CMS Control",
        brandCopy: "A modular, live-data college management workspace with meetings, chat, and reusable product components.",
        title: session.role === "STAFF" ? "Staff Dashboard" : "Admin Dashboard",
        subtitle: "Live metrics, activity, finance, academics, and communication in one SaaS shell",
        searchPlaceholder: "Search students, courses, meetings, or fees",
        quickActions: [
            { label: "Students", href: buildHref("admin/students.html"), iconName: "users", variant: "button-secondary" },
            { label: "Teachers", href: buildHref("admin/teachers.html"), iconName: "award", variant: "button-secondary" },
            { label: "Meetings", href: buildHref("meetings.html"), iconName: "video", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading dashboard", description: "Fetching live backend data for the main workspace." }
        ]
    });

    root.innerHTML = '<div class="loading-state">Loading the admin dashboard...</div>';

    try {
        const [summary, feeSummary, meetings, students, attendance] = await Promise.all([
            apiRequest("/api/dashboard"),
            apiRequest("/api/reports/fees/summary"),
            apiRequest("/api/meetings"),
            fetchPagedCollection("/api/students/page", { sortDir: "desc" }),
            fetchPagedCollection("/api/attendance/page", { sortDir: "desc" })
        ]);

        renderDashboard(root, {
            session,
            summary,
            feeSummary,
            meetings,
            students,
            attendance
        });
    } catch (error) {
        root.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
