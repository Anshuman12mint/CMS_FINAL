import {
    apiRequest,
    asArray,
    buildHref,
    escapeHtml,
    formatDateTime,
    formatNumber,
    getRoleName,
    readQueryParam,
    renderEmptyState,
    renderErrorState,
    renderStatusBadge,
    requireSession,
    toLocalDateTimeInput,
    fromLocalDateTimeInput
} from "./core.js";
import { mountAppShell, updateShellNotifications } from "./components/layout.js";
import { renderStatCard } from "./components/card.js";
import { renderFormGrid, serializeForm } from "./components/form.js";
import { openModal, closeModal } from "./components/modal.js";
import { renderMeetingRoom } from "./components/meeting-room.js";
import { registerAssistantContext } from "./components/chatbot.js";

let session = null;
let pageRoot = null;
let meetings = [];
let courses = [];
let selectedMeetingId = null;
let currentFilter = "all";
let pollHandle = null;

function canCreateMeetings() {
    const role = String(session?.role || "").toUpperCase();
    return ["ADMIN", "STAFF", "TEACHER"].includes(role);
}

function getMeetingBucket(meeting) {
    const status = String(meeting.status || "").toLowerCase();
    if (status.includes("ended") || status.includes("past")) {
        return "past";
    }
    if (status.includes("live") || status.includes("active") || status.includes("ongoing")) {
        return "ongoing";
    }
    return "upcoming";
}

function filteredMeetings() {
    return currentFilter === "all"
        ? meetings
        : meetings.filter(function (meeting) {
            return getMeetingBucket(meeting) === currentFilter;
        });
}

function buildMeetingPayload(values) {
    return {
        title: values.title || null,
        description: values.description || null,
        courseCode: values.courseCode || null,
        scheduledStartAt: fromLocalDateTimeInput(values.scheduledStartAt),
        scheduledEndAt: fromLocalDateTimeInput(values.scheduledEndAt),
        roomType: values.roomType || null,
        visibility: values.visibility || null,
        recordingEnabled: String(values.recordingEnabled || "").toLowerCase() === "true",
        settingsJson: null
    };
}

function renderMeetingList() {
    const target = document.getElementById("meeting-list");
    const visibleMeetings = filteredMeetings();

    if (!visibleMeetings.length) {
        target.innerHTML = renderEmptyState("No meetings match this filter yet.");
        return;
    }

    target.innerHTML = '<div class="meeting-list">' + visibleMeetings.map(function (meeting) {
        const activeClass = meeting.meetingId === selectedMeetingId ? " active" : "";
        return [
            '<button class="meeting-card',
            activeClass,
            '" type="button" data-meeting-id="',
            escapeHtml(meeting.meetingId),
            '"><span class="meeting-card-title">',
            escapeHtml(meeting.title || "Untitled meeting"),
            '</span><span class="meeting-card-meta">',
            escapeHtml(formatDateTime(meeting.scheduledStartAt)),
            '</span><span class="meeting-card-meta">',
            escapeHtml((meeting.courseCode || meeting.audienceType || "Open audience") + " · " + (meeting.roomType || "class")),
            '</span><span class="meeting-card-meta">',
            escapeHtml((meeting.visibility || "public_internal") + (meeting.recordingEnabled ? " · recording on" : " · recording off")),
            "</span>",
            renderStatusBadge(meeting.status),
            "</button>"
        ].join("");
    }).join("") + "</div>";

    target.querySelectorAll("[data-meeting-id]").forEach(function (button) {
        button.addEventListener("click", function () {
            selectedMeetingId = Number(button.getAttribute("data-meeting-id"));
            renderMeetingList();
            void loadMeetingRoom();
        });
    });
}

function openMeetingModal(meeting = null) {
    const title = meeting ? "Edit Meeting" : "Create Meeting";
    const description = meeting
        ? "Update meeting metadata, schedule, visibility, and recording settings."
        : "Create a new room with title, schedule, course scope, and room metadata.";

    openModal({
        title,
        description,
        wide: true,
        body: [
            '<form id="meeting-form" class="field-grid">',
            renderFormGrid([
                { name: "title", label: "Title", value: meeting?.title || "", required: true },
                { name: "courseCode", label: "Audience Course", type: "select", value: meeting?.courseCode || "", options: [{ value: "", label: "Open meeting" }].concat(courses.map(function (course) { return { value: course.courseCode, label: course.courseCode + " - " + (course.courseName || "") }; })) },
                { name: "scheduledStartAt", label: "Start Time", type: "datetime-local", value: toLocalDateTimeInput(meeting?.scheduledStartAt || new Date()), required: true },
                { name: "scheduledEndAt", label: "End Time", type: "datetime-local", value: toLocalDateTimeInput(meeting?.scheduledEndAt || new Date(Date.now() + 60 * 60 * 1000)) },
                { name: "roomType", label: "Room Type", type: "select", value: meeting?.roomType || "class", options: ["class", "office_hours", "event", "private"] },
                { name: "visibility", label: "Visibility", type: "select", value: meeting?.visibility || (meeting?.courseCode ? "course" : "public_internal"), options: ["course", "invite_only", "public_internal"] },
                { name: "recordingEnabled", label: "Recording", type: "select", value: String(Boolean(meeting?.recordingEnabled)), options: [{ value: "false", label: "Off" }, { value: "true", label: "Enabled" }] },
                { name: "description", label: "Description", type: "textarea", value: meeting?.description || "", full: true, rows: 4 }
            ]),
            '<div id="meeting-form-status" class="status-banner info compact">',
            meeting ? "Save to update the room metadata in the meetings backend." : "Save to create a room in the live meetings backend.",
            '</div><div class="button-row"><button class="button" type="submit">',
            meeting ? "Save Meeting" : "Create Meeting",
            '</button><button class="button-quiet" type="button" id="cancel-meeting-form">Cancel</button></div></form>'
        ].join(""),
        onOpen: function () {
            document.getElementById("cancel-meeting-form").addEventListener("click", closeModal);
            document.getElementById("meeting-form").addEventListener("submit", async function (event) {
                event.preventDefault();
                const status = document.getElementById("meeting-form-status");
                status.textContent = meeting ? "Saving meeting..." : "Creating meeting...";
                status.className = "status-banner info compact";

                try {
                    const values = serializeForm(event.currentTarget);
                    const payload = buildMeetingPayload(values);
                    const saved = meeting
                        ? await apiRequest("/api/meetings/" + meeting.meetingId, { method: "PUT", body: payload })
                        : await apiRequest("/api/meetings", { method: "POST", body: payload });

                    status.textContent = meeting ? "Meeting updated." : "Meeting created.";
                    status.className = "status-banner success compact";
                    selectedMeetingId = saved.meetingId;
                    await refreshMeetings();
                    await loadMeetingRoom();
                    closeModal();
                } catch (error) {
                    status.textContent = error.message;
                    status.className = "status-banner error compact";
                }
            });
        }
    });
}

function wireMeetingActions(meeting) {
    const actionTarget = document.getElementById("meeting-actions");
    if (!actionTarget) {
        return;
    }

    const actions = [];
    if (meeting.canJoin) {
        actions.push('<button class="button" type="button" id="join-meeting-action">Join Meeting</button>');
    }
    if (meeting.joinUrl) {
        actions.push('<a class="button-secondary" href="' + escapeHtml(meeting.joinUrl) + '" target="_blank" rel="noreferrer">Open Provider</a>');
    }
    if (meeting.canManage) {
        actions.push('<button class="button-secondary" type="button" id="edit-meeting-action">Edit</button>');
    }
    actions.push('<button class="button-quiet" type="button" id="leave-meeting-action">Leave</button>');
    if (meeting.canManage) {
        actions.push('<button class="button-danger" type="button" id="end-meeting-action">End Meeting</button>');
    }
    actionTarget.innerHTML = actions.join("");

    const joinButton = document.getElementById("join-meeting-action");
    if (joinButton) {
        joinButton.addEventListener("click", async function () {
            try {
                const response = await apiRequest("/api/meetings/" + selectedMeetingId + "/join", { method: "POST" });
                if (response?.joinUrl) {
                    window.open(response.joinUrl, "_blank", "noopener");
                }
                await refreshMeetings();
                await loadMeetingRoom();
            } catch (error) {
                document.getElementById("meeting-room-root").innerHTML += renderErrorState(error.message);
            }
        });
    }

    const editButton = document.getElementById("edit-meeting-action");
    if (editButton) {
        editButton.addEventListener("click", function () {
            openMeetingModal(meeting);
        });
    }

    const leaveButton = document.getElementById("leave-meeting-action");
    if (leaveButton) {
        leaveButton.addEventListener("click", async function () {
            try {
                await apiRequest("/api/meetings/" + selectedMeetingId + "/leave", { method: "POST" });
                await refreshMeetings();
                await loadMeetingRoom();
            } catch (error) {
                document.getElementById("meeting-room-root").innerHTML += renderErrorState(error.message);
            }
        });
    }

    const endButton = document.getElementById("end-meeting-action");
    if (endButton) {
        endButton.addEventListener("click", async function () {
            try {
                await apiRequest("/api/meetings/" + selectedMeetingId + "/end", { method: "POST" });
                await refreshMeetings();
                await loadMeetingRoom();
            } catch (error) {
                document.getElementById("meeting-room-root").innerHTML += renderErrorState(error.message);
            }
        });
    }
}

async function loadMeetingRoom() {
    const target = document.getElementById("meeting-room-root");

    if (!selectedMeetingId) {
        target.innerHTML = renderEmptyState("Select a meeting to open its room and conversation.");
        return;
    }

    target.innerHTML = '<div class="loading-state">Loading meeting room...</div>';

    try {
        const [meeting, messages] = await Promise.all([
            apiRequest("/api/meetings/" + selectedMeetingId),
            apiRequest("/api/meetings/" + selectedMeetingId + "/messages")
        ]);

        target.innerHTML = renderMeetingRoom({
            meeting,
            messages,
            currentSession: session
        });

        wireMeetingActions(meeting);

        const chatForm = document.getElementById("chat-form");
        if (chatForm) {
            chatForm.addEventListener("submit", async function (event) {
                event.preventDefault();
                const input = document.getElementById("message-text");
                const status = document.getElementById("chat-status");
                const value = input.value.trim();

                if (!value) {
                    return;
                }

                status.textContent = "Sending message...";
                status.className = "status-banner info compact";

                try {
                    await apiRequest("/api/meetings/" + selectedMeetingId + "/messages", {
                        method: "POST",
                        body: { messageText: value }
                    });
                    input.value = "";
                    status.textContent = "Message sent.";
                    status.className = "status-banner success compact";
                    await loadMeetingRoom();
                } catch (error) {
                    status.textContent = error.message;
                    status.className = "status-banner error compact";
                }
            });
        }
    } catch (error) {
        target.innerHTML = renderErrorState(error.message);
    }
}

async function refreshMeetings(selectFromQuery = false) {
    meetings = asArray(await apiRequest("/api/meetings"));
    const queryMeetingId = Number(readQueryParam("meetingId") || 0);

    if (selectFromQuery && queryMeetingId && meetings.some(function (meeting) {
        return meeting.meetingId === queryMeetingId;
    })) {
        selectedMeetingId = queryMeetingId;
    }

    if (!meetings.some(function (meeting) { return meeting.meetingId === selectedMeetingId; })) {
        selectedMeetingId = meetings[0] ? meetings[0].meetingId : null;
    }

    if (!selectedMeetingId && meetings[0]) {
        selectedMeetingId = meetings[0].meetingId;
    }

    renderMeetingSummary();
    renderMeetingList();
}

function renderMeetingSummary() {
    const upcoming = meetings.filter(function (meeting) { return getMeetingBucket(meeting) === "upcoming"; });
    const ongoing = meetings.filter(function (meeting) { return getMeetingBucket(meeting) === "ongoing"; });
    const past = meetings.filter(function (meeting) { return getMeetingBucket(meeting) === "past"; });
    const participants = meetings.reduce(function (sum, meeting) {
        return sum + asArray(meeting.participants).length;
    }, 0);
    const recordingEnabledCount = meetings.filter(function (meeting) {
        return Boolean(meeting.recordingEnabled);
    }).length;
    const summaryTarget = document.getElementById("meeting-summary");

    summaryTarget.innerHTML = [
        renderStatCard({ label: "Upcoming", value: formatNumber(upcoming.length), note: "Scheduled rooms waiting to start.", iconName: "calendar", accent: "info" }),
        renderStatCard({ label: "Ongoing", value: formatNumber(ongoing.length), note: "Rooms currently marked live or active.", iconName: "video", accent: "success" }),
        renderStatCard({ label: "Recording On", value: formatNumber(recordingEnabledCount), note: "Rooms where recording is enabled.", iconName: "award", accent: "warning" }),
        renderStatCard({ label: "Participants", value: formatNumber(participants), note: "Visible participant entries across rooms.", iconName: "users" })
    ].join("");

    updateShellNotifications([
        {
            title: "Meetings loaded",
            description: formatNumber(meetings.length) + " rooms are visible for " + getRoleName(session.role) + "."
        },
        {
            title: "Live rooms",
            description: formatNumber(ongoing.length) + " meetings are currently ongoing."
        },
        {
            title: "Room metadata",
            description: "Visibility, room type, host, provider, and recording state are visible inside the room view."
        }
    ]);

    registerAssistantContext({
        pageTitle: "the meetings workspace",
        summary: [
            formatNumber(meetings.length) + " meeting rooms are currently visible.",
            formatNumber(upcoming.length) + " are upcoming, " + formatNumber(ongoing.length) + " are ongoing, and " + formatNumber(recordingEnabledCount) + " have recording enabled.",
            "Opening a room shows the iframe preview, participant list, provider metadata, and live meeting chat."
        ],
        suggestions: [
            "Summarize meetings",
            "How many rooms are ongoing?",
            "How do I create a meeting?",
            "Which meetings have recording enabled?"
        ],
        metrics: {
            meetings: formatNumber(meetings.length) + " visible rooms",
            meetingNote: formatNumber(ongoing.length) + " ongoing, " + formatNumber(upcoming.length) + " upcoming, " + formatNumber(past.length) + " past."
        }
    });
}

function renderLayout() {
    pageRoot.innerHTML = [
        '<section class="page-header"><div><span class="section-kicker">Meetings</span><h3>Meeting rooms and live conversation</h3><p>Browse scheduled sessions, open the room surface, manage participants, and review room type, visibility, host, provider, and recording settings.</p></div><div class="toolbar-actions">',
        canCreateMeetings() ? '<button class="button" type="button" id="create-meeting-button">Create Meeting</button>' : "",
        '<a class="button-secondary" href="',
        buildHref("chat.html"),
        '">Open Chat</a></div></section><section class="stats-grid" id="meeting-summary"></section><section class="meeting-layout"><div class="page-panel"><div class="toolbar"><div><span class="section-kicker">Meeting list</span><h4 class="page-panel-title">Visible rooms</h4></div><div class="field"><label for="meeting-status-filter">Filter</label><select id="meeting-status-filter"><option value="all">All</option><option value="upcoming">Upcoming</option><option value="ongoing">Ongoing</option><option value="past">Past</option></select></div></div><div id="meeting-list"></div></div><div id="meeting-room-root"></div></section>'
    ].join("");

    document.getElementById("meeting-status-filter").value = currentFilter;
    document.getElementById("meeting-status-filter").addEventListener("change", function (event) {
        currentFilter = event.target.value;
        renderMeetingList();
    });

    const quickAction = document.querySelector('[data-quick-action="create-meeting"]');
    if (quickAction) {
        quickAction.addEventListener("click", function () {
            openMeetingModal();
        });
    }

    const createButton = document.getElementById("create-meeting-button");
    if (createButton) {
        createButton.addEventListener("click", function () {
            openMeetingModal();
        });
    }
}

async function init() {
    session = requireSession(["Admin", "Staff", "Teacher", "Student"]);
    if (!session) {
        return;
    }

    pageRoot = mountAppShell({
        session,
        currentKey: "meetings",
        workspaceLabel: "Meetings Center",
        brandTitle: "Live Sessions",
        brandCopy: "Integrated room views, participant lists, and persistent meeting chat for the college workspace.",
        title: "Meetings",
        subtitle: "Meeting dashboard, room metadata, and live room chat in a single module",
        searchPlaceholder: "Search meetings or room titles",
        quickActions: canCreateMeetings()
            ? [
                { label: "Create Meeting", action: "create-meeting", iconName: "plus", variant: "button" },
                { label: "Chat", href: buildHref("chat.html"), iconName: "message", variant: "button-secondary" }
            ]
            : [
                { label: "Chat", href: buildHref("chat.html"), iconName: "message", variant: "button-secondary" }
            ],
        notifications: [
            { title: "Loading meetings", description: "Fetching rooms, participants, metadata, and live chat history." }
        ]
    });

    pageRoot.innerHTML = '<div class="loading-state">Loading meetings...</div>';

    try {
        if (canCreateMeetings()) {
            courses = asArray(await apiRequest("/api/courses"));
        }

        renderLayout();
        await refreshMeetings(true);
        await loadMeetingRoom();

        if (pollHandle) {
            clearInterval(pollHandle);
        }
        pollHandle = setInterval(async function () {
            try {
                await refreshMeetings();
                await loadMeetingRoom();
            } catch (_) {
                // Keep visible data and avoid interrupting the current view on background polling.
            }
        }, 7000);
    } catch (error) {
        pageRoot.innerHTML = renderErrorState(error.message);
    }
}

document.addEventListener("DOMContentLoaded", init);
