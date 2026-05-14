import {
    byId,
    completeRegistration,
    escapeHtml,
    getApiBaseDisplayValue,
    getRoleName,
    getRoleHomeHref,
    getSession,
    getSessionDisplayName,
    getSessionLoginId,
    getStoredApiBase,
    login,
    logout,
    normalizeApiBase,
    registerCheck
} from "./core.js";

const registrationState = {
    registrationToken: null,
    role: "",
    loginId: "",
    profileSummary: null,
    profileType: "",
    profileId: null
};

function normalizeCollegeIdInput(value) {
    return String(value || "").replace(/\s+/g, "").toUpperCase().trim();
}

function connectionState() {
    const override = normalizeApiBase(byId("api-base")?.value || getStoredApiBase());
    const origin = window.location.origin && window.location.origin !== "null" ? window.location.origin : "";

    if (override) {
        return {
            target: override,
            mode: "Override active",
            badge: "Override"
        };
    }

    if (window.location.protocol === "file:") {
        return {
            target: getApiBaseDisplayValue(),
            mode: "Local file preview",
            badge: "Preview"
        };
    }

    return {
        target: origin || getApiBaseDisplayValue(),
        mode: "Backend-served",
        badge: "Auto"
    };
}

function renderConnectionCard() {
    const state = connectionState();
    byId("connection-target").textContent = state.target;
    byId("connection-mode").textContent = state.mode;
    byId("connection-mode-badge").textContent = state.badge;
}

function setStatus(elementId, message, tone = "info") {
    const element = byId(elementId);
    if (!element) {
        return;
    }

    element.textContent = message;
    element.className = "status-banner " + tone;
}

function setAuthMode(mode, options = {}) {
    const { focus = true } = options;
    const isRegister = mode === "register";
    const signInButton = byId("mode-sign-in");
    const registerButton = byId("mode-register");
    const signInSection = byId("sign-in-section");
    const registerSection = byId("register-section");

    signInButton.classList.toggle("active", !isRegister);
    signInButton.setAttribute("aria-selected", String(!isRegister));
    registerButton.classList.toggle("active", isRegister);
    registerButton.setAttribute("aria-selected", String(isRegister));

    signInSection.classList.toggle("active", !isRegister);
    signInSection.hidden = isRegister;
    registerSection.classList.toggle("active", isRegister);
    registerSection.hidden = !isRegister;

    if (focus) {
        requestAnimationFrame(function () {
            const targetId = isRegister ? "register-login-id" : "login-id";
            byId(targetId)?.focus();
        });
    }
}

function setFormBusy(form, busy) {
    if (!form) {
        return;
    }

    form.classList.toggle("is-busy", busy);
    form.querySelectorAll("button, input, select, textarea").forEach(function (element) {
        element.disabled = busy;
    });

    const submitButton = form.querySelector('button[type="submit"]');
    if (!submitButton) {
        return;
    }

    if (!submitButton.dataset.defaultLabel) {
        submitButton.dataset.defaultLabel = submitButton.textContent.trim();
    }

    submitButton.textContent = busy
        ? (submitButton.dataset.busyLabel || "Working...")
        : submitButton.dataset.defaultLabel;
}

function clearRegistrationState() {
    registrationState.registrationToken = null;
    registrationState.role = "";
    registrationState.loginId = "";
    registrationState.profileSummary = null;
    registrationState.profileType = "";
    registrationState.profileId = null;
}

function renderSessionBanner() {
    const banner = byId("active-session");
    const session = getSession();
    if (!banner) {
        return;
    }

    if (!session?.accessToken) {
        banner.innerHTML = "";
        return;
    }

    banner.innerHTML = [
        '<div class="notice-strip">',
        '<div><strong>Active session</strong><span class="muted">',
        escapeHtml(getSessionDisplayName(session)),
        " is signed in as ",
        escapeHtml(getRoleName(session.role)),
        getSessionLoginId(session) ? " using " + escapeHtml(getSessionLoginId(session)) : "",
        " against ",
        escapeHtml(connectionState().target),
        "</span></div>",
        '<div class="button-row">',
        '<a class="button-secondary" href="',
        getRoleHomeHref(session.role),
        '">Continue</a>',
        '<button class="button-quiet" type="button" id="clear-session">Log Out</button>',
        "</div></div>"
    ].join("");

    const clearButton = byId("clear-session");
    if (clearButton) {
        clearButton.addEventListener("click", async function () {
            await logout();
        });
    }
}

function resetRegistrationFlow(options = {}) {
    const { keepInputs = false } = options;
    clearRegistrationState();

    byId("register-summary").innerHTML = "";
    byId("register-summary").classList.add("hidden");
    byId("register-complete-form").classList.add("hidden");
    setStatus("register-complete-status", "After verification, set your password to activate the linked account.", "info");
    setStatus("register-check-status", "Use the same college ID stored on your existing record.", "info");

    if (!keepInputs) {
        byId("register-check-form").reset();
        byId("register-role").value = "Student";
        byId("register-password").value = "";
        byId("register-password-confirm").value = "";
    }

    updatePasswordRules();
}

function renderRegistrationSummary(payload) {
    const summary = payload.profileSummary || {};
    const detailRows = [
        { label: "Role", value: payload.role || "--" },
        { label: "Profile Type", value: payload.profileType || "--" },
        { label: "Profile ID", value: payload.profileId || "--" },
        { label: "College ID", value: payload.loginId || summary.code || "--" },
        { label: "Name", value: summary.fullName || "--" },
        { label: "Email", value: summary.maskedEmail || "--" },
        { label: "Course", value: summary.courseCode || "--" },
        { label: "Department", value: summary.department || "--" }
    ];

    byId("register-summary").innerHTML = [
        '<div class="auth-summary-card-inner">',
        '<div class="toolbar"><div><span class="section-kicker">Verified Profile</span><h4 class="page-panel-title">',
        escapeHtml(summary.fullName || payload.loginId || "Existing profile found"),
        '</h4><p class="muted">This record is eligible for self-registration. Review the linked profile details and set a password.</p></div>',
        '<span class="tag">Eligible</span></div>',
        '<div class="detail-grid">',
        detailRows.map(function (item) {
            return '<div class="detail-pair"><span>' + escapeHtml(item.label) + '</span><strong>' + escapeHtml(item.value) + "</strong></div>";
        }).join(""),
        "</div></div>"
    ].join("");
    byId("register-summary").classList.remove("hidden");
    byId("register-complete-form").classList.remove("hidden");
}

function updatePasswordRules() {
    const password = byId("register-password")?.value || "";
    const confirmPassword = byId("register-password-confirm")?.value || "";
    const rules = {
        length: password.length >= 8,
        letter: /[A-Za-z]/.test(password),
        number: /\d/.test(password),
        match: password.length > 0 && password === confirmPassword
    };

    document.querySelectorAll("[data-rule]").forEach(function (ruleNode) {
        const ruleKey = ruleNode.getAttribute("data-rule");
        ruleNode.classList.toggle("is-met", Boolean(rules[ruleKey]));
    });
}

function wirePasswordToggles() {
    document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
        button.addEventListener("click", function () {
            const targetId = button.getAttribute("data-password-toggle");
            const target = byId(targetId);
            if (!target) {
                return;
            }

            const nextType = target.type === "password" ? "text" : "password";
            target.type = nextType;
            button.textContent = nextType === "password" ? "Show" : "Hide";
            button.setAttribute("aria-label", nextType === "password" ? "Show password" : "Hide password");
        });
    });
}

function wireConnectionControls() {
    const apiBaseInput = byId("api-base");
    if (!apiBaseInput) {
        return;
    }

    apiBaseInput.addEventListener("input", renderConnectionCard);
    apiBaseInput.addEventListener("blur", function () {
        apiBaseInput.value = normalizeApiBase(apiBaseInput.value.trim());
        renderConnectionCard();
    });
}

function wireCollegeIdNormalization() {
    ["login-id", "register-login-id"].forEach(function (elementId) {
        const input = byId(elementId);
        if (!input) {
            return;
        }

        const normalize = function () {
            input.value = normalizeCollegeIdInput(input.value);
        };

        input.addEventListener("change", normalize);
        input.addEventListener("blur", normalize);
    });
}

function wirePasswordRuleUpdates() {
    ["register-password", "register-password-confirm"].forEach(function (elementId) {
        const input = byId(elementId);
        if (!input) {
            return;
        }

        input.addEventListener("input", updatePasswordRules);
    });
}

async function handleSubmit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const loginId = normalizeCollegeIdInput(byId("login-id").value);
    const password = byId("password").value.trim();
    const apiBase = normalizeApiBase(byId("api-base").value.trim());

    byId("login-id").value = loginId;
    byId("api-base").value = apiBase;
    renderConnectionCard();

    if (!loginId || !password) {
        setStatus("login-status", "Enter your college ID and password first.", "error");
        return;
    }

    setStatus("login-status", "Signing in...", "info");
    setFormBusy(form, true);

    try {
        const session = await login(loginId, password, apiBase);
        setStatus("login-status", "Login successful. Opening your workspace...", "success");
        window.location.href = getRoleHomeHref(session.role);
    } catch (error) {
        setStatus("login-status", error.message, "error");
    } finally {
        setFormBusy(form, false);
    }
}

async function handleRegisterCheck(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const role = byId("register-role").value;
    const loginId = normalizeCollegeIdInput(byId("register-login-id").value);
    const dob = byId("register-dob").value;
    const apiBase = normalizeApiBase(byId("api-base").value.trim());

    byId("register-login-id").value = loginId;
    byId("api-base").value = apiBase;
    renderConnectionCard();

    if (!role || !loginId || !dob) {
        setStatus("register-check-status", "Choose a role, enter your college ID, and provide your date of birth.", "error");
        return;
    }

    setStatus("register-check-status", "Verifying your college record...", "info");
    byId("register-password").value = "";
    byId("register-password-confirm").value = "";
    byId("register-summary").classList.add("hidden");
    byId("register-complete-form").classList.add("hidden");
    updatePasswordRules();
    setFormBusy(form, true);

    try {
        const response = await registerCheck(role, loginId, dob, apiBase);
        registrationState.registrationToken = response.registrationToken;
        registrationState.role = response.role;
        registrationState.loginId = response.loginId;
        registrationState.profileSummary = response.profileSummary;
        registrationState.profileType = response.profileType;
        registrationState.profileId = response.profileId;

        renderRegistrationSummary(response);
        setStatus("register-check-status", "Profile verified. Create your password to complete registration.", "success");
    } catch (error) {
        resetRegistrationFlow({ keepInputs: true });
        setStatus("register-check-status", error.message, "error");
    } finally {
        setFormBusy(form, false);
    }
}

async function handleRegisterComplete(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const password = byId("register-password").value.trim();
    const confirmPassword = byId("register-password-confirm").value.trim();
    const apiBase = normalizeApiBase(byId("api-base").value.trim());

    byId("api-base").value = apiBase;
    renderConnectionCard();

    if (!registrationState.registrationToken) {
        setStatus("register-complete-status", "Verify your profile first before setting a password.", "error");
        return;
    }

    if (password.length < 8) {
        setStatus("register-complete-status", "Use a password with at least 8 characters.", "error");
        return;
    }

    if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        setStatus("register-complete-status", "Use a password that includes both letters and numbers.", "error");
        return;
    }

    if (password !== confirmPassword) {
        setStatus("register-complete-status", "Passwords do not match yet.", "error");
        return;
    }

    setStatus("register-complete-status", "Activating your account...", "info");
    setFormBusy(form, true);

    try {
        const session = await completeRegistration(registrationState.registrationToken, password, apiBase);
        setStatus("register-complete-status", "Registration complete. Opening your workspace...", "success");
        window.location.href = getRoleHomeHref(session.role);
    } catch (error) {
        setStatus("register-complete-status", error.message, "error");
    } finally {
        setFormBusy(form, false);
    }
}

function wireModeButtons() {
    document.querySelectorAll("[data-auth-mode]").forEach(function (button) {
        button.addEventListener("click", function () {
            setAuthMode(button.getAttribute("data-auth-mode"));
        });
    });

    byId("open-register-flow").addEventListener("click", function () {
        setAuthMode("register");
    });

    byId("reset-register-flow").addEventListener("click", function () {
        resetRegistrationFlow();
        byId("register-login-id").focus();
    });

    byId("edit-register-details").addEventListener("click", function () {
        resetRegistrationFlow({ keepInputs: true });
        setStatus("register-check-status", "Update your details and verify the record again.", "warning");
        byId("register-login-id").focus();
    });
}

document.addEventListener("DOMContentLoaded", function () {
    byId("api-base").value = getStoredApiBase();
    renderConnectionCard();
    renderSessionBanner();
    setAuthMode("sign-in", { focus: false });
    wireModeButtons();
    wirePasswordToggles();
    wireConnectionControls();
    wireCollegeIdNormalization();
    wirePasswordRuleUpdates();
    resetRegistrationFlow({ keepInputs: true });
    byId("login-form").addEventListener("submit", handleSubmit);
    byId("register-check-form").addEventListener("submit", handleRegisterCheck);
    byId("register-complete-form").addEventListener("submit", handleRegisterComplete);
});
