import { escapeHtml, getSessionDisplayName } from "../core.js";
import { createLocalAssistantClient, buildAssistantWelcome } from "./assistant-client.js";
import { icon } from "./icons.js";

let sessionState = null;
let contextState = {
    pageTitle: "this workspace",
    summary: [],
    suggestions: [],
    metrics: {}
};
let messageState = [];
let assistantClient = createLocalAssistantClient();

function ensureAssistantRoot() {
    let root = document.getElementById("assistant-root");
    if (!root) {
        root = document.createElement("div");
        root.id = "assistant-root";
        document.body.appendChild(root);
    }
    return root;
}

function buildWelcomeMessage() {
    return buildAssistantWelcome(sessionState, contextState);
}

function renderMessages() {
    const root = ensureAssistantRoot();
    const suggestions = contextState.suggestions || [];
    root.innerHTML = [
        '<button class="floating-bot" type="button" id="assistant-toggle" aria-label="Open AI assistant">',
        icon("bot"),
        "</button>",
        '<section class="floating-panel" id="assistant-panel"><header class="floating-panel-head"><div><span class="section-kicker">AI chatbot</span><h4>Campus Copilot</h4><p class="muted assistant-meta">',
        escapeHtml(getSessionDisplayName(sessionState) || "Guest"),
        '</p></div><button class="icon-button" type="button" id="assistant-close" aria-label="Close">',
        icon("close"),
        '</button></header><div class="floating-panel-body" id="assistant-messages">',
        messageState.map(function (message) {
            return '<article class="bot-message ' + escapeHtml(message.role) + '"><p>' + escapeHtml(message.text) + "</p></article>";
        }).join(""),
        '</div><div class="bot-suggestions">',
        suggestions.slice(0, 4).map(function (suggestion) {
            return '<button class="bot-chip" type="button" data-bot-suggestion="' + escapeHtml(suggestion) + '">' + escapeHtml(suggestion) + "</button>";
        }).join(""),
        '</div><form class="floating-panel-foot" id="assistant-form"><textarea id="assistant-input" placeholder="Ask about this page, meetings, fees, attendance, or next steps"></textarea><button class="button" type="submit">Ask</button></form></section>'
    ].join("");

    const panel = document.getElementById("assistant-panel");
    const toggle = document.getElementById("assistant-toggle");
    const close = document.getElementById("assistant-close");
    const form = document.getElementById("assistant-form");
    const body = document.getElementById("assistant-messages");

    toggle.addEventListener("click", function () {
        panel.classList.add("open");
    });

    close.addEventListener("click", function () {
        panel.classList.remove("open");
    });

    root.querySelectorAll("[data-bot-suggestion]").forEach(function (button) {
        button.addEventListener("click", function () {
            void handleQuestion(button.getAttribute("data-bot-suggestion") || "");
        });
    });

    form.addEventListener("submit", function (event) {
        event.preventDefault();
        const input = document.getElementById("assistant-input");
        const value = input.value.trim();
        if (!value) {
            return;
        }
        input.value = "";
        void handleQuestion(value);
    });

    body.scrollTop = body.scrollHeight;
}

async function handleQuestion(input) {
    messageState.push({ role: "user", text: input });
    messageState.push({ role: "bot", text: "Thinking..." });
    renderMessages();

    try {
        const reply = await assistantClient.reply(input, {
            context: contextState,
            session: sessionState
        });
        messageState[messageState.length - 1] = { role: "bot", text: reply };
    } catch (_) {
        messageState[messageState.length - 1] = {
            role: "bot",
            text: "I could not complete that request right now, but I can still summarize the current page state."
        };
    }

    renderMessages();
    document.getElementById("assistant-panel").classList.add("open");
}

export function setAssistantClient(client) {
    if (client && typeof client.reply === "function") {
        assistantClient = client;
    }
}

export function registerAssistantContext(context) {
    contextState = {
        ...contextState,
        ...context
    };

    if (!messageState.length) {
        messageState = [{ role: "bot", text: buildWelcomeMessage() }];
    } else {
        messageState[0] = { role: "bot", text: buildWelcomeMessage() };
    }

    renderMessages();
}

export function mountAssistant(session) {
    sessionState = session;
    if (!messageState.length) {
        messageState = [{ role: "bot", text: buildWelcomeMessage() }];
    } else {
        messageState[0] = { role: "bot", text: buildWelcomeMessage() };
    }
    renderMessages();
}
