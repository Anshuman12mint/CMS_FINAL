import {
    apiRequest,
    asArray,
    buildHref,
    escapeHtml,
    formatCurrency,
    formatDate,
    formatDateTime,
    formatNumber,
    getSessionLoginId,
    getMeetingsHref,
    renderEmptyState,
    renderErrorState,
    requireSession
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderListCard, renderStatCard } from "./components/card.js";
import { registerAssistantContext } from "./components/chatbot.js";

function studentName(student) {
    return [student?.firstName, student?.lastName].filter(Boolean).join(" ") || "Student";
}

function attendanceRatio(quickStats) {
    const total = Number(quickStats?.totalAttendanceRecords || 0);
    const present = Number(quickStats?.presentDays || 0);
    if (!total) {
        return "--";
    }
    return Math.round((present / total) * 100) + "%";
}

async function init() {
    const session = requireSession(["Student"]);
    if (!session) {
        return;
    }

    const root = mountAppShell({
        session,
        currentKey: "student",
        workspaceLabel: "Student Portal",
        brandTitle: "My Campus",
        brandCopy: "A personal student workspace for attendance, fees, marks, meetings, and chatbot support.",
        title: "Student Dashboard",
        subtitle: "Your attendance, finance, results, and meeting access in a polished SaaS shell",
        searchPlaceholder: "Search marks, fees, or meetings",
        quickActions: [
            { label: "Meetings", href: buildHref("meetings.html"), iconName: "video", variant: "button" },
            { label: "Chat", href: buildHref("chat.html"), iconName: "message", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading portal", description: "Fetching your linked student records and activity." }
        ]
    });

    root.innerHTML = '<div class="loading-state">Loading your student portal...</div>';

    const dashboard = session.dashboard;
    if (!dashboard || dashboard.type !== "student") {
        root.innerHTML = renderErrorState("This session does not include a student dashboard payload. Sign in again to refresh the browser session.");
        return;
    }

    const student = dashboard.student;
    if (!student) {
        root.innerHTML = renderErrorState(dashboard.message || "This account does not have a linked student profile. Access to the student portal depends on an identity-linked student record.");
        return;
    }

    try {
        const [meetings, subjects] = await Promise.all([
            apiRequest("/api/meetings"),
            apiRequest("/api/subjects", {
                query: {
                    courseCode: student.courseCode || undefined
                }
            })
        ]);

        const quickStats = dashboard.quickStats || {};
        const recentAttendance = asArray(dashboard.recentAttendance);
        const recentFees = asArray(dashboard.recentFees);
        const pendingFees = asArray(dashboard.pendingFees);
        const recentMarks = asArray(dashboard.recentMarks);
        const subjectMap = new Map(asArray(subjects).map(function (subject) {
            return [subject.subjectId, subject.subjectName || subject.subjectCode || ("Subject " + subject.subjectId)];
        }));
        const pendingAmount = Number(quickStats.pendingFeesAmount || 0);
        const visibleMeetings = asArray(meetings);
        const attendanceHealth = attendanceRatio(quickStats);

        root.innerHTML = [
            '<section class="page-header"><div><span class="section-kicker">Student summary</span><h3>Hello, ',
            escapeHtml(studentName(student)),
            '</h3><p>Your attendance, fee, and assessment records come from the authenticated student dashboard payload, with meetings loaded live from the backend.</p></div><div class="toolbar-actions"><a class="button" href="',
            buildHref("meetings.html"),
            '">Meetings</a><a class="button-secondary" href="',
            buildHref("chat.html"),
            '">Chat</a></div></section>',
            '<section class="stats-grid">',
            renderStatCard({ label: "Attendance", value: attendanceHealth, note: formatNumber(quickStats.presentDays) + " present days in visible history.", iconName: "calendar", accent: "success" }),
            renderStatCard({ label: "Pending Fees", value: formatCurrency(pendingAmount), note: formatNumber(quickStats.pendingFeeCount) + " dues still pending.", iconName: "wallet", accent: "warning" }),
            renderStatCard({ label: "Marks Recorded", value: formatNumber(quickStats.marksRecorded), note: "Assessments currently published in the system.", iconName: "award", accent: "info" }),
            renderStatCard({ label: "Meetings", value: formatNumber(visibleMeetings.length), note: "Meeting rooms available to your account.", iconName: "video" }),
            '</section><section class="panel-grid"><article class="page-panel"><span class="section-kicker">Profile</span><h4 class="page-panel-title">Student card</h4><div class="detail-grid"><div class="detail-pair"><span>College ID</span><strong>',
            escapeHtml(student.studentCode || getSessionLoginId(session) || "--"),
            '</strong></div><div class="detail-pair"><span>Login ID</span><strong>',
            escapeHtml(getSessionLoginId(session) || "--"),
            '</strong></div><div class="detail-pair"><span>Linked Profile</span><strong>',
            escapeHtml((session.profileType || "Student") + " · " + (session.profileId || student.studentId || "--")),
            '</strong></div><div class="detail-pair"><span>Course</span><strong>',
            escapeHtml(student.courseCode || "--"),
            '</strong></div><div class="detail-pair"><span>Admission Date</span><strong>',
            escapeHtml(formatDate(student.admissionDate)),
            '</strong></div><div class="detail-pair"><span>Email</span><strong>',
            escapeHtml(student.email || "--"),
            '</strong></div><div class="detail-pair"><span>Phone</span><strong>',
            escapeHtml(student.phoneNumber || "--"),
            '</strong></div><div class="detail-pair"><span>Guardian</span><strong>',
            escapeHtml(student.guardianName || "--"),
            '</strong></div><div class="detail-pair"><span>Blood Group</span><strong>',
            escapeHtml(student.bloodGroup || "--"),
            '</strong></div></div></article><article class="page-panel"><span class="section-kicker">Upcoming activity</span><h4 class="page-panel-title">What needs attention</h4><div class="list-stack">',
            renderListCard({
                title: pendingFees.length ? "Pending fee reminder" : "Fees are clear",
                description: pendingFees.length ? formatCurrency(pendingAmount) + " is still pending in your visible fee ledger." : "There are no pending fee items in your current view.",
                status: pendingFees.length ? "Pending" : "Clear",
                iconName: "wallet"
            }),
            renderListCard({
                title: "Attendance view",
                description: "Your current visible attendance ratio is " + attendanceHealth + ".",
                status: Number(quickStats.totalAttendanceRecords || 0) ? "Active" : "Waiting",
                iconName: "calendar"
            }),
            renderListCard({
                title: "Meetings available",
                description: formatNumber(visibleMeetings.length) + " meeting rooms are currently visible to you.",
                status: visibleMeetings.length ? "Available" : "Quiet",
                iconName: "video",
                actions: '<a class="inline-link" href="' + buildHref("meetings.html") + '">Open meetings</a>'
            }),
            '</div></article></section><section class="section-grid"><article class="page-panel"><span class="section-kicker">Recent attendance</span><h4 class="page-panel-title">Attendance feed</h4><div class="list-stack">',
            (recentAttendance.length ? recentAttendance.map(function (record) {
                return renderListCard({
                    title: formatDate(record.date),
                    description: "Attendance record for this day.",
                    status: record.status,
                    iconName: "calendar"
                });
            }).join("") : renderEmptyState("No attendance history is visible yet.")),
            '</div></article><article class="page-panel"><span class="section-kicker">Fees</span><h4 class="page-panel-title">Recent fee items</h4><div class="list-stack">',
            (recentFees.length ? recentFees.map(function (fee) {
                return renderListCard({
                    title: formatCurrency(fee.amount),
                    description: "Due " + formatDate(fee.dueDate) + ".",
                    status: fee.status,
                    iconName: "wallet"
                });
            }).join("") : renderEmptyState("No fee items are visible yet.")),
            '</div></article></section><section class="panel-grid"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Results</span><h4 class="page-panel-title">Recent marks</h4></div><span class="tag">',
            escapeHtml(formatNumber(quickStats.marksRecorded)),
            ' records</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Subject</th><th>Exam Type</th><th>Score</th><th>Grade</th></tr></thead><tbody>',
            (recentMarks.length ? recentMarks.map(function (mark) {
                return "<tr><td>" + escapeHtml(subjectMap.get(mark.subjectId) || ("Subject " + mark.subjectId)) + "</td><td>" + escapeHtml(mark.examType || "--") + "</td><td>" + escapeHtml(mark.marksObtained || "--") + "/" + escapeHtml(mark.maxMarks || "--") + "</td><td>" + escapeHtml(mark.grade || "--") + "</td></tr>";
            }).join("") : '<tr><td colspan="4">' + renderEmptyState("No marks are visible yet.") + "</td></tr>"),
            '</tbody></table></div></article><article class="page-panel"><span class="section-kicker">Meetings</span><h4 class="page-panel-title">Rooms you can join</h4><div class="list-stack">',
            (visibleMeetings.length ? visibleMeetings.slice(0, 5).map(function (meeting) {
                return renderListCard({
                    title: meeting.title || "Untitled meeting",
                    description: meeting.description || "Live room access from your student portal.",
                    meta: formatDateTime(meeting.scheduledStartAt),
                    status: meeting.status,
                    iconName: "video",
                    actions: '<a class="inline-link" href="' + getMeetingsHref(meeting.meetingId) + '">Join and chat</a>'
                });
            }).join("") : renderEmptyState("No meetings are currently available to your account.")),
            "</div></article></section>"
        ].join("");

        updateShellNotifications([
            {
                title: "Attendance snapshot",
                description: "Your current visible attendance ratio is " + attendanceHealth + "."
            },
            {
                title: "Pending dues",
                description: pendingFees.length ? formatCurrency(pendingAmount) + " remains pending." : "No pending fee records are visible."
            },
            {
                title: "Meetings ready",
                description: formatNumber(visibleMeetings.length) + " meeting rooms are available from your portal."
            }
        ]);

        registerAssistantContext({
            pageTitle: "the student portal",
            summary: [
                "Your attendance ratio is " + attendanceHealth + ".",
                "Pending fees total " + formatCurrency(pendingAmount) + " across " + formatNumber(quickStats.pendingFeeCount) + " records.",
                formatNumber(quickStats.marksRecorded) + " marks and " + formatNumber(visibleMeetings.length) + " meetings are visible from this portal."
            ],
            suggestions: [
                "Summarize my portal",
                "How much is pending in fees?",
                "What is my attendance status?",
                "How many meetings can I join?"
            ],
            metrics: {
                attendance: attendanceHealth,
                attendanceNote: "Recent attendance cards sit in the left activity column.",
                pendingFees: formatCurrency(pendingAmount),
                pendingFeeNote: formatNumber(quickStats.pendingFeeCount) + " fee records are currently pending.",
                marks: formatNumber(quickStats.marksRecorded) + " mark entries",
                marksNote: "Recent results are shown in the marks table.",
                meetings: formatNumber(visibleMeetings.length) + " visible meeting rooms",
                meetingNote: "Use Meetings or Chat to open the room conversation view."
            }
        });
    } catch (error) {
        root.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
