import { getSessionDisplayName } from "../core.js";

function formatSummary(context) {
    return context.summary && context.summary.length
        ? context.summary.slice(0, 3).join(" ")
        : "I can summarize this page, point you to the right workflow, and help interpret the live data.";
}

function buildMetricsResponse(input, context) {
    const metrics = context.metrics || {};

    if ((/fee|pending|dues|payment/.test(input)) && metrics.pendingFees !== undefined) {
        return "Pending fees are at " + metrics.pendingFees + ". " + (metrics.pendingFeeNote || "");
    }
    if (/attendance|present|absent/.test(input) && metrics.attendance !== undefined) {
        return "Attendance snapshot: " + metrics.attendance + ". " + (metrics.attendanceNote || "");
    }
    if (/mark|grade|score|assessment/.test(input) && metrics.marks !== undefined) {
        return "Marks snapshot: " + metrics.marks + ". " + (metrics.marksNote || "");
    }
    if (/meeting|session|call|room/.test(input) && metrics.meetings !== undefined) {
        return "Meetings overview: " + metrics.meetings + ". " + (metrics.meetingNote || "");
    }
    if (/student/.test(input) && metrics.students !== undefined) {
        return "Students in view: " + metrics.students + ". " + (metrics.studentNote || "");
    }
    if (/teacher|faculty/.test(input) && metrics.teachers !== undefined) {
        return "Teachers in view: " + metrics.teachers + ". " + (metrics.teacherNote || "");
    }
    if (/course|subject|academics/.test(input) && metrics.courses !== undefined) {
        return "Academic setup snapshot: " + metrics.courses + ". " + (metrics.courseNote || "");
    }
    return "";
}

export function buildAssistantWelcome(session, context) {
    const displayName = getSessionDisplayName(session) || "there";
    return "Hi " + displayName + ". Ask me about " + context.pageTitle + ", current numbers, or where to go next.";
}

export function createLocalAssistantClient() {
    return {
        async reply(rawInput, options = {}) {
            const input = String(rawInput || "").trim().toLowerCase();
            const context = options.context || {
                pageTitle: "this workspace",
                summary: [],
                suggestions: [],
                metrics: {}
            };
            const session = options.session || null;

            if (!input) {
                return "Send me a question and I will summarize the live page state for you.";
            }

            if (/hello|hi|hey/.test(input)) {
                return buildAssistantWelcome(session, context);
            }

            if (/help|what can you do|how to use/.test(input)) {
                const suggestions = (context.suggestions || []).slice(0, 4).join(", ");
                return "I can explain this page, summarize live metrics, and point you to likely next actions. Try: " + suggestions + ".";
            }

            if (/summary|summarize|overview|status/.test(input)) {
                return formatSummary(context);
            }

            if (/where|navigate|open|go to|next/.test(input)) {
                return "Use the sidebar for the main modules, and the quick actions in the top bar for the fastest path. " + formatSummary(context);
            }

            const metricResponse = buildMetricsResponse(input, context);
            if (metricResponse) {
                return metricResponse;
            }

            return "Here is the short version: " + formatSummary(context);
        }
    };
}
