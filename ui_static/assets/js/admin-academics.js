import {
    apiRequest,
    asArray,
    buildHref,
    escapeHtml,
    formatNumber,
    renderEmptyState,
    renderErrorState,
    requireSession
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderListCard, renderStatCard } from "./components/card.js";
import { renderFormGrid, serializeForm } from "./components/form.js";
import { openModal, closeModal } from "./components/modal.js";
import { registerAssistantContext } from "./components/chatbot.js";

let pageRoot = null;
let courses = [];
let subjects = [];
let selectedCourseCode = "";

function normalizeCoursePayload(values, existing) {
    return {
        courseCode: existing?.courseCode || values.courseCode || null,
        courseName: values.courseName || null,
        courseDescription: values.courseDescription || null
    };
}

function normalizeSubjectPayload(values) {
    return {
        subjectName: values.subjectName || null,
        subjectCode: values.subjectCode || null,
        courseCode: values.courseCode || null,
        subjectDescription: values.subjectDescription || null
    };
}

function getSubjectsForCourse(courseCode) {
    return subjects.filter(function (subject) {
        return !courseCode || subject.courseCode === courseCode;
    });
}

function renderCourseTable() {
    const target = document.getElementById("courses-table");

    if (!courses.length) {
        target.innerHTML = '<tr><td colspan="4">' + renderEmptyState("No courses exist yet. Add one to start the academic structure.") + "</td></tr>";
        return;
    }

    target.innerHTML = courses.map(function (course) {
        const count = getSubjectsForCourse(course.courseCode).length;
        return [
            '<tr><td><strong>',
            escapeHtml(course.courseCode || "--"),
            '</strong></td><td>',
            escapeHtml(course.courseName || "--"),
            '</td><td>',
            escapeHtml(course.courseDescription || "--"),
            '</td><td><div class="button-row"><button class="button-secondary compact-button" type="button" data-course-open="',
            escapeHtml(course.courseCode),
            '">Subjects</button><button class="button-quiet compact-button" type="button" data-course-edit="',
            escapeHtml(course.courseCode),
            '">Edit</button><span class="tag">',
            escapeHtml(formatNumber(count)),
            " subjects</span></div></td></tr>"
        ].join("");
    }).join("");

    target.querySelectorAll("[data-course-open]").forEach(function (button) {
        button.addEventListener("click", function () {
            selectedCourseCode = button.getAttribute("data-course-open") || "";
            renderSubjectPanel();
        });
    });

    target.querySelectorAll("[data-course-edit]").forEach(function (button) {
        button.addEventListener("click", function () {
            const code = button.getAttribute("data-course-edit");
            const course = courses.find(function (item) {
                return item.courseCode === code;
            });
            openCourseModal(course);
        });
    });
}

function renderSubjectPanel() {
    const heading = document.getElementById("subject-heading");
    const target = document.getElementById("subjects-table");
    const select = document.getElementById("subject-course-filter");
    const availableSubjects = getSubjectsForCourse(selectedCourseCode);

    select.innerHTML = '<option value="">All Courses</option>' + courses.map(function (course) {
        const selected = course.courseCode === selectedCourseCode ? ' selected' : "";
        return '<option value="' + escapeHtml(course.courseCode) + '"' + selected + ">" + escapeHtml(course.courseCode + " - " + (course.courseName || "")) + "</option>";
    }).join("");

    heading.textContent = selectedCourseCode ? "Subjects for " + selectedCourseCode : "Subjects";

    if (!availableSubjects.length) {
        target.innerHTML = '<tr><td colspan="5">' + renderEmptyState("No subjects match the current course filter yet.") + "</td></tr>";
        return;
    }

    target.innerHTML = availableSubjects.map(function (subject) {
        return [
            "<tr><td><strong>",
            escapeHtml(subject.subjectCode || "--"),
            '</strong></td><td>',
            escapeHtml(subject.subjectName || "--"),
            '</td><td>',
            escapeHtml(subject.courseCode || "--"),
            '</td><td>',
            escapeHtml(subject.subjectDescription || "--"),
            '</td><td><button class="button-quiet compact-button" type="button" data-subject-edit="',
            escapeHtml(subject.subjectId),
            '">Edit</button></td></tr>'
        ].join("");
    }).join("");

    target.querySelectorAll("[data-subject-edit]").forEach(function (button) {
        button.addEventListener("click", function () {
            const subjectId = Number(button.getAttribute("data-subject-edit"));
            const subject = subjects.find(function (item) {
                return item.subjectId === subjectId;
            });
            openSubjectModal(subject);
        });
    });
}

function openCourseModal(course = null) {
    openModal({
        title: course ? "Edit Course" : "Add Course",
        description: course
            ? "Update the academic program details that subjects and rosters depend on."
            : "Create a new course for admissions, subjects, and reporting workflows.",
        body: [
            '<form id="course-form" class="field-grid">',
            renderFormGrid([
                { name: "courseCode", label: "Course Code", value: course?.courseCode || "", required: true },
                { name: "courseName", label: "Course Name", value: course?.courseName || "", required: true },
                { name: "courseDescription", label: "Description", type: "textarea", value: course?.courseDescription || "", full: true, rows: 4 }
            ]),
            '<div id="course-form-status" class="status-banner info compact">Save to update the live academics structure.</div>',
            '<div class="button-row"><button class="button" type="submit">',
            course ? "Save Course" : "Create Course",
            '</button><button class="button-quiet" type="button" id="cancel-course-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-course-form").addEventListener("click", closeModal);
            document.getElementById("course-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("course-form-status");
                status.textContent = "Saving course...";
                status.className = "status-banner info compact";

                try {
                    const values = serializeForm(event.currentTarget);
                    const payload = normalizeCoursePayload(values, course);
                    await apiRequest(course ? "/api/courses/" + course.courseCode : "/api/courses", {
                        method: course ? "PUT" : "POST",
                        body: payload
                    });
                    status.textContent = "Course saved.";
                    status.className = "status-banner success compact";
                    await loadPageData(course?.courseCode || payload.courseCode);
                    closeModal();
                } catch (error) {
                    status.textContent = error.message;
                    status.className = "status-banner error compact";
                }
            });
        }
    });
}

function openSubjectModal(subject = null) {
    openModal({
        title: subject ? "Edit Subject" : "Add Subject",
        description: subject
            ? "Update the subject metadata used by marks, teachers, and course mapping."
            : "Create a subject and map it to the correct course.",
        body: [
            '<form id="subject-form" class="field-grid">',
            renderFormGrid([
                { name: "subjectCode", label: "Subject Code", value: subject?.subjectCode || "", required: true },
                { name: "subjectName", label: "Subject Name", value: subject?.subjectName || "", required: true },
                { name: "courseCode", label: "Course", type: "select", value: subject?.courseCode || selectedCourseCode || "", required: true, options: [{ value: "", label: "Select course" }].concat(courses.map(function (course) { return { value: course.courseCode, label: course.courseCode + " - " + (course.courseName || "") }; })) },
                { name: "subjectDescription", label: "Description", type: "textarea", value: subject?.subjectDescription || "", full: true, rows: 4 }
            ]),
            '<div id="subject-form-status" class="status-banner info compact">Save to update the live subject catalog.</div>',
            '<div class="button-row"><button class="button" type="submit">',
            subject ? "Save Subject" : "Create Subject",
            '</button><button class="button-quiet" type="button" id="cancel-subject-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-subject-form").addEventListener("click", closeModal);
            document.getElementById("subject-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("subject-form-status");
                status.textContent = "Saving subject...";
                status.className = "status-banner info compact";

                try {
                    const values = serializeForm(event.currentTarget);
                    const payload = normalizeSubjectPayload(values);
                    await apiRequest(subject ? "/api/subjects/" + subject.subjectId : "/api/subjects", {
                        method: subject ? "PUT" : "POST",
                        body: payload
                    });
                    status.textContent = "Subject saved.";
                    status.className = "status-banner success compact";
                    await loadPageData(payload.courseCode || selectedCourseCode);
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
    const averageSubjects = courses.length
        ? Math.round((subjects.length / courses.length) * 10) / 10
        : 0;
    const richCourseCount = courses.filter(function (course) {
        return getSubjectsForCourse(course.courseCode).length > 0;
    }).length;

    pageRoot.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">Academics</span><h3>Courses and subject catalog</h3><p>Manage the academic structure that powers admissions, teaching assignments, marks, and timetable-level workflows.</p></div><div class="toolbar-actions"><button class="button" type="button" id="add-course-button">Add Course</button><button class="button-secondary" type="button" id="add-subject-button">Add Subject</button></div></section>',
        '<section class="stats-grid">',
        renderStatCard({ label: "Courses", value: formatNumber(courses.length), note: "Programs available for admission and reporting.", iconName: "book" }),
        renderStatCard({ label: "Subjects", value: formatNumber(subjects.length), note: "Mapped across the academic catalog.", iconName: "award", accent: "info" }),
        renderStatCard({ label: "Mapped Courses", value: formatNumber(richCourseCount), note: "Courses that already have subject coverage.", iconName: "dashboard", accent: "success" }),
        renderStatCard({ label: "Avg Subjects", value: averageSubjects ? String(averageSubjects) : "--", note: "Average subject load per course.", iconName: "chart", accent: "warning" }),
        '</section><section class="panel-grid"><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Courses</span><h4 class="page-panel-title">Academic programs</h4></div><span class="tag">',
        escapeHtml(formatNumber(courses.length)),
        ' active</span></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Code</th><th>Name</th><th>Description</th><th>Action</th></tr></thead><tbody id="courses-table"></tbody></table></div></article><article class="page-panel scroll"><div class="toolbar"><div><span class="section-kicker">Subjects</span><h4 class="page-panel-title" id="subject-heading">Subjects</h4></div><div class="field"><label for="subject-course-filter">Course Filter</label><select id="subject-course-filter"></select></div></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Subject Code</th><th>Subject Name</th><th>Course</th><th>Description</th><th>Action</th></tr></thead><tbody id="subjects-table"></tbody></table></div></article></section>',
        '<section class="section-grid"><article class="page-panel"><span class="section-kicker">Coverage</span><h4 class="page-panel-title">Programs with strongest setup</h4><div class="list-stack">',
        (courses.length ? courses.slice().sort(function (left, right) {
            return getSubjectsForCourse(right.courseCode).length - getSubjectsForCourse(left.courseCode).length;
        }).slice(0, 4).map(function (course) {
            return renderListCard({
                title: course.courseCode + " - " + (course.courseName || "Course"),
                description: course.courseDescription || "No description yet.",
                meta: formatNumber(getSubjectsForCourse(course.courseCode).length) + " subjects mapped",
                status: getSubjectsForCourse(course.courseCode).length ? "Ready" : "Needs subjects",
                iconName: "book"
            });
        }).join("") : renderEmptyState("Create courses to see academic coverage insights.")),
        '</div></article><article class="page-panel"><span class="section-kicker">Flow-on effects</span><h4 class="page-panel-title">Where this structure is used</h4><div class="list-stack">',
        renderListCard({
            title: "Teacher assignment",
            description: "Subjects and courses power faculty mapping and teaching dashboards.",
            status: "Integrated",
            iconName: "users",
            actions: '<a class="inline-link" href="' + buildHref("teacher/workspace.html") + '">Teacher workspace</a>'
        }),
        renderListCard({
            title: "Marks and assessments",
            description: "Subject selection narrows assessment entry, grades, and reports.",
            status: "Integrated",
            iconName: "award",
            actions: '<a class="inline-link" href="' + buildHref("admin/marks.html") + '">Marks module</a>'
        }),
        renderListCard({
            title: "Admissions",
            description: "Course codes feed the student admission form and roster filter logic.",
            status: "Integrated",
            iconName: "users",
            actions: '<a class="inline-link" href="' + buildHref("admin/students.html") + '">Student center</a>'
        }),
        "</div></article></section>"
    ].join("");

    document.getElementById("add-course-button").addEventListener("click", function () {
        openCourseModal();
    });
    document.getElementById("add-subject-button").addEventListener("click", function () {
        openSubjectModal();
    });
    document.getElementById("subject-course-filter").addEventListener("change", function (event) {
        selectedCourseCode = event.target.value;
        renderSubjectPanel();
    });

    const courseQuickAction = document.querySelector('[data-quick-action="create-course"]');
    if (courseQuickAction) {
        courseQuickAction.addEventListener("click", function () {
            openCourseModal();
        });
    }
    const subjectQuickAction = document.querySelector('[data-quick-action="create-subject"]');
    if (subjectQuickAction) {
        subjectQuickAction.addEventListener("click", function () {
            openSubjectModal();
        });
    }

    renderCourseTable();
    renderSubjectPanel();
}

async function loadPageData(preferredCourseCode = "") {
    const [courseRecords, subjectRecords] = await Promise.all([
        apiRequest("/api/courses"),
        apiRequest("/api/subjects")
    ]);

    courses = asArray(courseRecords);
    subjects = asArray(subjectRecords);
    selectedCourseCode = preferredCourseCode || selectedCourseCode || (courses[0] ? courses[0].courseCode : "");

    renderLayout();

    updateShellNotifications([
        {
            title: "Academic catalog loaded",
            description: formatNumber(courses.length) + " courses and " + formatNumber(subjects.length) + " subjects are available."
        },
        {
            title: "Create flows ready",
            description: "Use Add Course or Add Subject for live backend updates."
        },
        {
            title: "Cross-module impact",
            description: "Changes here feed student admissions, marks, and teacher assignment views."
        }
    ]);

    registerAssistantContext({
        pageTitle: "academics setup",
        summary: [
            "There are " + formatNumber(courses.length) + " courses and " + formatNumber(subjects.length) + " subjects in the catalog.",
            "Course and subject forms are live and reusable through modal components.",
            "This page feeds teacher assignments, marks entry, and student admissions."
        ],
        suggestions: [
            "Summarize academics setup",
            "How many courses do we have?",
            "How do I add a subject?",
            "Which course has the most subjects?"
        ],
        metrics: {
            courses: formatNumber(courses.length) + " courses and " + formatNumber(subjects.length) + " subjects",
            courseNote: "Filter the subject panel by course to focus the catalog."
        }
    });
}

async function init() {
    const session = requireSession(["Admin", "Staff"]);
    if (!session) {
        return;
    }

    pageRoot = mountAppShell({
        session,
        currentKey: "academics",
        workspaceLabel: "Academics",
        brandTitle: "Curriculum Structure",
        brandCopy: "Reusable tables and forms for course programs, subjects, and academic setup.",
        title: "Courses & Subjects",
        subtitle: "Academic catalog management with shared CRUD components",
        searchPlaceholder: "Search course or subject names",
        quickActions: [
            { label: "Add Course", action: "create-course", iconName: "plus", variant: "button" },
            { label: "Add Subject", action: "create-subject", iconName: "award", variant: "button-secondary" }
        ],
        notifications: [
            { title: "Loading academics", description: "Fetching courses and subjects from the live backend." }
        ]
    });

    pageRoot.innerHTML = '<div class="loading-state">Loading academic setup...</div>';

    try {
        await loadPageData();
    } catch (error) {
        pageRoot.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
