import {
    apiRequest,
    asArray,
    buildHref,
    escapeHtml,
    fetchPagedCollection,
    formatDate,
    formatDateTime,
    formatNumber,
    getSessionLoginId,
    getMeetingsHref,
    renderEmptyState,
    renderErrorState,
    renderStatusBadge,
    requireSession
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderListCard, renderStatCard } from "./components/card.js";
import { registerAssistantContext } from "./components/chatbot.js";

function teacherName(teacher) {
    return [teacher?.firstName, teacher?.lastName].filter(Boolean).join(" ") || "Teacher";
}

async function init() {
    const session = requireSession(["Teacher"]);
    if (!session) {
        return;
    }

    const root = mountAppShell({
        session,
        currentKey: "teacher",
        workspaceLabel: "Teacher Workspace",
        brandTitle: "Faculty Flow",
        brandCopy: "A high-frequency teaching workspace for assigned courses, subjects, students, meetings, and marks.",
        title: "Teacher Dashboard",
        subtitle: "Your classes, subjects, meetings, and recent academic activity in one place",
        searchPlaceholder: "Search subjects, students, or meetings",
        quickActions: [
            { label: "Meetings", href: buildHref("meetings.html"), iconName: "video", variant: "button" },
            { label: "Chat", href: buildHref("chat.html"), iconName: "message", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading workspace", description: "Fetching teacher profile, courses, students, and meetings." }
        ]
    });

    root.innerHTML = '<div class="loading-state">Loading your teaching workspace...</div>';

    const dashboard = session.dashboard;
    if (!dashboard || dashboard.type !== "teacher") {
        root.innerHTML = renderErrorState("This session does not include a teacher dashboard payload. Sign in again to refresh the browser session.");
        return;
    }

    const teacher = dashboard.teacher;
    if (!teacher) {
        root.innerHTML = renderErrorState(dashboard.message || "This account does not have a linked teacher profile. Access to the teacher workspace depends on an identity-linked teacher record.");
        return;
    }

    try {
        const [students, marks, meetings] = await Promise.all([
            fetchPagedCollection("/api/students/page", { sortDir: "desc" }),
            fetchPagedCollection("/api/marks/page", { sortDir: "desc" }),
            apiRequest("/api/meetings")
        ]);

        const assignedCourses = asArray(dashboard.courses);
        const assignedSubjects = asArray(dashboard.subjects);
        const quickStats = dashboard.quickStats || {};
        const teacherCourseCodes = asArray(teacher.courseCodes);
        const teacherSubjectIds = asArray(teacher.subjectIds);
        const classStudents = asArray(students).filter(function (student) {
            return teacherCourseCodes.includes(student.courseCode);
        });
        const visibleMarks = asArray(marks).filter(function (mark) {
            return teacherSubjectIds.includes(mark.subjectId);
        }).slice(0, 8);
        const visibleMeetings = asArray(meetings);
        const subjectMap = new Map(assignedSubjects.map(function (subject) {
            return [subject.subjectId, subject.subjectName || subject.subjectCode || ("Subject " + subject.subjectId)];
        }));
        const studentsByCourse = dashboard.studentsByCourse || {};

        root.innerHTML = [
            '<section class="page-header"><div><span class="section-kicker">Teaching overview</span><h3>Welcome back, ',
            escapeHtml(teacherName(teacher)),
            '</h3><p>Your assigned courses and subjects come from the authenticated teacher dashboard payload, with students, marks, and meetings refreshed live from the backend.</p></div><div class="toolbar-actions"><a class="button" href="',
            buildHref("meetings.html"),
            '">Open Meetings</a><a class="button-secondary" href="',
            buildHref("chat.html"),
            '">Chat</a></div></section>',
            '<section class="stats-grid">',
            renderStatCard({ label: "Assigned Courses", value: formatNumber(quickStats.assignedCourses), note: "Programs mapped to your faculty profile.", iconName: "book" }),
            renderStatCard({ label: "Assigned Subjects", value: formatNumber(quickStats.assignedSubjects), note: "Subjects currently under your responsibility.", iconName: "award", accent: "info" }),
            renderStatCard({ label: "Students Covered", value: formatNumber(quickStats.studentsInAssignedCourses), note: "Students enrolled across your assigned courses.", iconName: "users", accent: "success" }),
            renderStatCard({ label: "Meetings Visible", value: formatNumber(visibleMeetings.length), note: "Rooms you can open, join, or manage.", iconName: "video", accent: "warning" }),
            '</section><section class="panel-grid"><article class="page-panel"><span class="section-kicker">Identity</span><h4 class="page-panel-title">Faculty card</h4><div class="detail-grid"><div class="detail-pair"><span>Teacher Code</span><strong>',
            escapeHtml(teacher.teacherCode || getSessionLoginId(session) || "--"),
            '</strong></div><div class="detail-pair"><span>Login ID</span><strong>',
            escapeHtml(getSessionLoginId(session) || "--"),
            '</strong></div><div class="detail-pair"><span>Linked Profile</span><strong>',
            escapeHtml((session.profileType || "Teacher") + " · " + (session.profileId || teacher.teacherId || "--")),
            '</strong></div><div class="detail-pair"><span>Department</span><strong>',
            escapeHtml(teacher.department || "--"),
            '</strong></div><div class="detail-pair"><span>Email</span><strong>',
            escapeHtml(teacher.email || "--"),
            '</strong></div><div class="detail-pair"><span>Phone</span><strong>',
            escapeHtml(teacher.phoneNumber || "--"),
            '</strong></div><div class="detail-pair"><span>Qualification</span><strong>',
            escapeHtml(teacher.qualification || "--"),
            '</strong></div><div class="detail-pair"><span>Hire Date</span><strong>',
            escapeHtml(formatDate(teacher.hireDate)),
            '</strong></div></div></article><article class="page-panel"><span class="section-kicker">Courses</span><h4 class="page-panel-title">Assigned courses</h4><div class="list-stack">',
            (assignedCourses.length ? assignedCourses.map(function (course) {
                const studentCount = Number(studentsByCourse[course.courseCode] || 0);
                return renderListCard({
                    title: (course.courseCode || "--") + " - " + (course.courseName || "Course"),
                    description: course.courseDescription || "No description available yet.",
                    meta: formatNumber(studentCount) + " students enrolled",
                    status: "Active",
                    iconName: "book"
                });
            }).join("") : renderEmptyState("No courses are currently assigned to this teacher profile.")),
            '</div></article><article class="page-panel"><span class="section-kicker">Subjects</span><h4 class="page-panel-title">Assigned subjects</h4><div class="list-stack">',
            (assignedSubjects.length ? assignedSubjects.map(function (subject) {
                return renderListCard({
                    title: subject.subjectName || subject.subjectCode || "Subject",
                    description: subject.subjectDescription || "No subject description is available yet.",
                    meta: subject.subjectCode || "Subject code pending",
                    status: subject.courseCode || "Open",
                    iconName: "award"
                });
            }).join("") : renderEmptyState("No subjects are currently mapped to this teacher profile.")),
            '</div></article></section><section class="section-grid"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Students</span><h4 class="page-panel-title">Class roster</h4></div><span class="tag">',
            escapeHtml(formatNumber(classStudents.length)),
            ' students</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Student</th><th>Course</th><th>Email</th><th>Admission</th></tr></thead><tbody>',
            (classStudents.length ? classStudents.slice(0, 10).map(function (student) {
                return "<tr><td><strong>" + escapeHtml([student.firstName, student.lastName].filter(Boolean).join(" ") || "Student") + "</strong><br><span class=\"muted\">ID " + escapeHtml(student.studentId) + "</span></td><td>" + escapeHtml(student.courseCode || "--") + "</td><td>" + escapeHtml(student.email || "--") + "</td><td>" + escapeHtml(formatDate(student.admissionDate)) + "</td></tr>";
            }).join("") : '<tr><td colspan="4">' + renderEmptyState("No students are currently linked to the teacher course list.") + "</td></tr>"),
            '</tbody></table></div></article><article class="page-panel"><span class="section-kicker">Meetings</span><h4 class="page-panel-title">Teaching sessions</h4><div class="list-stack">',
            (visibleMeetings.length ? visibleMeetings.slice(0, 5).map(function (meeting) {
                return renderListCard({
                    title: meeting.title || "Untitled meeting",
                    description: meeting.description || "Live meeting access for your teaching flow.",
                    meta: formatDateTime(meeting.scheduledStartAt),
                    status: meeting.status,
                    iconName: "video",
                    actions: '<a class="inline-link" href="' + getMeetingsHref(meeting.meetingId) + '">Join and chat</a>'
                });
            }).join("") : renderEmptyState("No meetings are visible for this account.")),
            '</div></article></section><section class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Recent assessments</span><h4 class="page-panel-title">Marks on your subjects</h4></div><a class="inline-link" href="',
            buildHref("chat.html"),
            '">Open teacher chat</a></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Student ID</th><th>Subject</th><th>Exam</th><th>Score</th><th>Status</th></tr></thead><tbody>',
            (visibleMarks.length ? visibleMarks.map(function (mark) {
                const ratio = Number(mark.maxMarks || 0) > 0
                    ? Math.round((Number(mark.marksObtained || 0) / Number(mark.maxMarks || 1)) * 100)
                    : 0;
                return "<tr><td>" + escapeHtml(mark.studentId || "--") + "</td><td>" + escapeHtml(subjectMap.get(mark.subjectId) || ("Subject " + mark.subjectId)) + "</td><td>" + escapeHtml(mark.examType || "--") + "</td><td>" + escapeHtml(mark.marksObtained || "--") + "/" + escapeHtml(mark.maxMarks || "--") + "</td><td>" + renderStatusBadge((ratio >= 75 ? "Strong" : ratio >= 50 ? "Watch" : "Review")) + "</td></tr>";
            }).join("") : '<tr><td colspan="5">' + renderEmptyState("No recent marks are available for your assigned subjects.") + "</td></tr>"),
            "</tbody></table></div></section>"
        ].join("");

        updateShellNotifications([
            {
                title: "Teaching load ready",
                description: formatNumber(quickStats.assignedCourses) + " courses and " + formatNumber(quickStats.assignedSubjects) + " subjects are mapped."
            },
            {
                title: "Student coverage",
                description: formatNumber(quickStats.studentsInAssignedCourses) + " students are visible across your classes."
            },
            {
                title: "Meetings available",
                description: formatNumber(visibleMeetings.length) + " teaching sessions can be opened from Meetings or Chat."
            }
        ]);

        registerAssistantContext({
            pageTitle: "the teacher dashboard",
            summary: [
                "You are assigned to " + formatNumber(quickStats.assignedCourses) + " courses and " + formatNumber(quickStats.assignedSubjects) + " subjects.",
                formatNumber(quickStats.studentsInAssignedCourses) + " students are visible across your course coverage.",
                "Meetings and marks for your subjects are available from this dashboard."
            ],
            suggestions: [
                "Summarize my teaching load",
                "How many students do I cover?",
                "How many meetings are available?",
                "Where are my recent marks?"
            ],
            metrics: {
                students: formatNumber(quickStats.studentsInAssignedCourses),
                studentNote: "Student roster is grouped by your assigned courses.",
                meetings: formatNumber(visibleMeetings.length) + " teacher-visible meetings",
                meetingNote: "Open Meetings to join sessions and use room chat.",
                marks: formatNumber(visibleMarks.length) + " recent marks on your subjects",
                marksNote: "Assessment rows are filtered by assigned subject IDs."
            }
        });
    } catch (error) {
        root.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
