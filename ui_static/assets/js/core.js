const SESSION_KEY = "cms_ui_session_v4";
const API_BASE_KEY = "cms_ui_api_base_v3";
const LOCAL_DEV_API_BASE = "http://localhost:8000";

function normalizeText(value) {
    return String(value || "").trim();
}

function normalizeNumber(value) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
}

function currentOrigin() {
    if (window.location.protocol === "http:" || window.location.protocol === "https:") {
        return window.location.origin;
    }
    return "";
}

function shouldSuggestLocalDevApi() {
    if (window.location.protocol === "file:") {
        return true;
    }

    const hostname = String(window.location.hostname || "").toLowerCase();
    const isLocalHost = hostname === "localhost" || hostname === "127.0.0.1";
    if (!isLocalHost) {
        return false;
    }

    const port = String(window.location.port || "");
    return port !== "" && port !== "80" && port !== "443" && port !== "8000";
}

function getDefaultApiBase() {
    return shouldSuggestLocalDevApi() ? LOCAL_DEV_API_BASE : "";
}

function getAuthToken(session = null) {
    const activeSession = session || getSession();
    return normalizeText(activeSession?.accessToken || activeSession?.token);
}

function getDashboardProfile(session) {
    const dashboard = session?.dashboard || {};
    return dashboard.student || dashboard.teacher || dashboard.staff || null;
}

function deriveDisplayName(session, role, loginId, username, email) {
    const dashboardProfile = getDashboardProfile(session);
    const profileName = [
        dashboardProfile?.firstName,
        dashboardProfile?.lastName
    ].filter(Boolean).join(" ").trim();

    return normalizeText(
        session?.displayName
        || profileName
        || loginId
        || username
        || email
        || getRoleName(role)
    );
}

function inferProfileType(role, studentId, teacherId, staffId) {
    if (studentId) {
        return "Student";
    }
    if (teacherId) {
        return "Teacher";
    }
    if (staffId) {
        return "Staff";
    }
    return role === "ADMIN" ? null : (role ? getRoleName(role) : null);
}

function inferProfileId(profileId, studentId, teacherId, staffId) {
    return profileId || studentId || teacherId || staffId || null;
}

function buildApiUrl(path, query = {}) {
    const base = getStoredApiBase();
    const pathname = String(path || "");
    return (base ? base + pathname : pathname) + buildQueryString(query);
}

function buildQueryString(query = {}) {
    const params = new URLSearchParams();
    Object.entries(query).forEach(function ([key, value]) {
        if (value === undefined || value === null || value === "") {
            return;
        }
        params.set(key, String(value));
    });
    const queryString = params.toString();
    return queryString ? "?" + queryString : "";
}

function buildNetworkErrorMessage(path) {
    const targetUrl = buildApiUrl(path);
    const targetLabel = targetUrl.startsWith("/")
        ? (currentOrigin() || LOCAL_DEV_API_BASE) + targetUrl
        : targetUrl;

    if (window.location.protocol === "file:") {
        return "Could not reach the backend at " + targetLabel + ". If you opened the HTML file directly, start the backend and either use http://localhost:8000/ or keep the API Base set to http://localhost:8000.";
    }

    return "Could not reach the backend at " + targetLabel + ". Make sure the backend is running and the browser origin is allowed by CORS.";
}

async function readResponsePayload(response) {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
        return await response.json();
    }
    if (response.status === 204) {
        return null;
    }
    return await response.text();
}

function extractErrorMessage(payload, fallback = "Request failed") {
    if (!payload) {
        return fallback;
    }
    if (typeof payload === "string") {
        return payload;
    }
    return payload.message || payload.detail || payload.error || fallback;
}

async function performRequest(path, options = {}) {
    const {
        method = "GET",
        body = undefined,
        auth = true,
        headers = {},
        query = {}
    } = options;

    const requestHeaders = {
        Accept: "application/json",
        ...headers
    };

    if (auth) {
        const token = getAuthToken();
        if (token) {
            requestHeaders.Authorization = "Bearer " + token;
        }
    }

    const requestOptions = {
        method,
        headers: requestHeaders
    };

    if (body !== undefined) {
        requestHeaders["Content-Type"] = "application/json";
        requestOptions.body = JSON.stringify(body);
    }

    try {
        return await fetch(buildApiUrl(path, query), requestOptions);
    } catch (error) {
        if (error instanceof TypeError) {
            throw new Error(buildNetworkErrorMessage(path));
        }
        throw error;
    }
}

async function refreshSession() {
    const session = getSession();
    const refreshToken = normalizeText(session?.refreshToken);
    if (!refreshToken) {
        return null;
    }

    const response = await performRequest("/api/auth/refresh", {
        method: "POST",
        auth: false,
        body: { refreshToken }
    });
    const payload = await readResponsePayload(response);
    if (!response.ok) {
        throw new Error(extractErrorMessage(payload, "Session refresh failed"));
    }

    const refreshedSession = normalizeSession(payload);
    saveSession(refreshedSession);
    return refreshedSession;
}

function normalizeSession(session) {
    if (!session || typeof session !== "object") {
        return null;
    }

    const accessToken = normalizeText(session.accessToken || session.token);
    const refreshToken = normalizeText(session.refreshToken);
    const role = normalizeRole(session.role);
    const loginId = normalizeText(session.loginId || session.username);
    const username = normalizeText(session.username || session.loginId);
    const email = normalizeText(session.email);
    const studentId = normalizeNumber(session.studentId);
    const teacherId = normalizeNumber(session.teacherId);
    const staffId = normalizeNumber(session.staffId);
    const userId = normalizeNumber(session.userId);
    const profileId = inferProfileId(normalizeNumber(session.profileId), studentId, teacherId, staffId);
    const profileType = normalizeText(session.profileType) || inferProfileType(role, studentId, teacherId, staffId);
    const accountStatus = normalizeText(session.accountStatus).toUpperCase() || "ACTIVE";
    const displayName = deriveDisplayName(session, role, loginId, username, email);

    return {
        ...session,
        accessToken,
        token: accessToken,
        refreshToken,
        tokenType: normalizeText(session.tokenType || "Bearer") || "Bearer",
        expiresAt: session.expiresAt || null,
        issuedAt: session.issuedAt || null,
        role,
        loginId,
        username,
        email,
        userId,
        studentId,
        teacherId,
        staffId,
        profileType,
        profileId,
        accountStatus,
        dashboard: session.dashboard || null,
        displayName
    };
}

function normalizeRole(role) {
    return normalizeText(role).toUpperCase();
}

export function byId(id) {
    return document.getElementById(id);
}

export function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

export function normalizeApiBase(value) {
    const normalized = normalizeText(value);
    if (!normalized) {
        return "";
    }
    return normalized.endsWith("/") ? normalized.slice(0, -1) : normalized;
}

export function getStoredApiBase() {
    const raw = localStorage.getItem(API_BASE_KEY);
    if (raw === null) {
        return getDefaultApiBase();
    }
    return normalizeApiBase(raw);
}

export function getApiBaseDisplayValue() {
    return getStoredApiBase() || currentOrigin() || LOCAL_DEV_API_BASE;
}

export function setStoredApiBase(value) {
    const normalized = normalizeApiBase(value);
    localStorage.setItem(API_BASE_KEY, normalized);
    return normalized;
}

export function getSession() {
    try {
        const raw = localStorage.getItem(SESSION_KEY);
        return raw ? normalizeSession(JSON.parse(raw)) : null;
    } catch (_) {
        return null;
    }
}

export function saveSession(session) {
    const normalized = normalizeSession(session);
    if (!normalized) {
        clearSession();
        return null;
    }
    localStorage.setItem(SESSION_KEY, JSON.stringify(normalized));
    return normalized;
}

export function clearSession() {
    localStorage.removeItem(SESSION_KEY);
}

export function getRoleName(role) {
    const normalized = normalizeRole(role);
    if (normalized === "ADMIN") {
        return "Admin";
    }
    if (normalized === "STAFF") {
        return "Staff";
    }
    if (normalized === "TEACHER") {
        return "Teacher";
    }
    if (normalized === "STUDENT") {
        return "Student";
    }
    return "User";
}

export function getSessionLoginId(session) {
    return normalizeText(session?.loginId || session?.username);
}

export function getSessionDisplayName(session) {
    return normalizeText(session?.displayName || getSessionLoginId(session) || session?.email || getRoleName(session?.role));
}

export function extractInitials(value) {
    const normalized = normalizeText(value);
    if (!normalized) {
        return "U";
    }

    const parts = normalized.split(/\s+/).filter(Boolean);
    if (parts.length === 1) {
        return parts[0].slice(0, 1).toUpperCase();
    }
    return (parts[0].slice(0, 1) + parts[1].slice(0, 1)).toUpperCase();
}

export function getSessionIdentityCandidates(session) {
    const candidates = [
        normalizeText(session?.loginId).toLowerCase(),
        normalizeText(session?.username).toLowerCase(),
        normalizeText(session?.email).toLowerCase()
    ].filter(Boolean);

    return Array.from(new Set(candidates));
}

export function messageBelongsToSession(message, session) {
    const sessionUserId = normalizeNumber(session?.userId);
    const messageUserId = normalizeNumber(message?.userId);
    if (sessionUserId && messageUserId && sessionUserId === messageUserId) {
        return true;
    }

    const sessionCandidates = getSessionIdentityCandidates(session);
    const messageCandidates = [
        normalizeText(message?.loginId).toLowerCase(),
        normalizeText(message?.username).toLowerCase(),
        normalizeText(message?.email).toLowerCase()
    ].filter(Boolean);

    return messageCandidates.some(function (candidate) {
        return sessionCandidates.includes(candidate);
    });
}

export function buildUserLinkMaps(users) {
    const linkMaps = {
        byStudentId: new Map(),
        byTeacherId: new Map(),
        byStaffId: new Map()
    };

    asArray(users).forEach(function (user) {
        const normalizedUser = normalizeSession(user) || user;
        if (normalizeNumber(normalizedUser.studentId)) {
            linkMaps.byStudentId.set(Number(normalizedUser.studentId), normalizedUser);
        }
        if (normalizeNumber(normalizedUser.teacherId)) {
            linkMaps.byTeacherId.set(Number(normalizedUser.teacherId), normalizedUser);
        }
        if (normalizeNumber(normalizedUser.staffId)) {
            linkMaps.byStaffId.set(Number(normalizedUser.staffId), normalizedUser);
        }
    });

    return linkMaps;
}

export function getLinkedUserForProfile(linkMaps, profileType, profileId) {
    const normalizedProfileId = normalizeNumber(profileId);
    if (!linkMaps || !normalizedProfileId) {
        return null;
    }

    const normalizedProfileType = normalizeRole(profileType);
    if (normalizedProfileType === "STUDENT") {
        return linkMaps.byStudentId.get(normalizedProfileId) || null;
    }
    if (normalizedProfileType === "TEACHER") {
        return linkMaps.byTeacherId.get(normalizedProfileId) || null;
    }
    if (normalizedProfileType === "STAFF") {
        return linkMaps.byStaffId.get(normalizedProfileId) || null;
    }
    return null;
}

export function getProfileLinkState(user) {
    if (!user) {
        return {
            label: "Ready to Register",
            description: "No linked account yet. This profile can use self-registration.",
            loginId: null,
            tone: "warning"
        };
    }

    const accountStatus = normalizeText(user.accountStatus).toUpperCase() || "ACTIVE";
    const loginId = getSessionLoginId(user);
    let label = "Linked";
    let tone = "success";

    if (accountStatus === "LOCKED") {
        label = "Linked · Locked";
        tone = "danger";
    } else if (accountStatus === "DISABLED") {
        label = "Linked · Disabled";
        tone = "danger";
    }

    return {
        label,
        description: (loginId || "Linked account") + " · " + accountStatus,
        loginId,
        tone
    };
}

export function getPathPrefix() {
    return /\/(admin|teacher|student)\//.test(window.location.pathname) ? "../" : "./";
}

export function buildHref(path) {
    const cleanPath = String(path || "").replace(/^\.?\//, "");
    return getPathPrefix() + cleanPath;
}

export function getRoleHomeHref(role) {
    const normalized = normalizeRole(role);
    if (normalized === "ADMIN" || normalized === "STAFF") {
        return buildHref("admin/dashboard.html");
    }
    if (normalized === "TEACHER") {
        return buildHref("teacher/workspace.html");
    }
    if (normalized === "STUDENT") {
        return buildHref("student/portal.html");
    }
    return buildHref("index.html");
}

export function getMeetingsHref(meetingId = null) {
    if (!meetingId) {
        return buildHref("meetings.html");
    }
    return buildHref("meetings.html") + "?meetingId=" + encodeURIComponent(meetingId);
}

export function redirectToIndex() {
    window.location.href = getPathPrefix() + "index.html";
}

export async function logout(options = {}) {
    const { redirect = true } = options;
    const session = getSession();
    const refreshToken = normalizeText(session?.refreshToken);

    try {
        if (refreshToken) {
            await performRequest("/api/auth/logout", {
                method: "POST",
                auth: false,
                body: { refreshToken }
            });
        }
    } catch (_) {
        // Clearing the local session is more important than surfacing logout transport failures.
    } finally {
        clearSession();
        if (redirect) {
            redirectToIndex();
        }
    }
}

export function attachLogoutHandlers() {
    document.querySelectorAll("[data-logout]").forEach(function (button) {
        button.addEventListener("click", async function () {
            await logout();
        });
    });
}

export async function apiRequest(path, options = {}) {
    const {
        auth = true,
        retryOnUnauthorized = true
    } = options;

    const response = await performRequest(path, options);
    const payload = await readResponsePayload(response);

    if (response.status === 401 && auth && retryOnUnauthorized) {
        try {
            await refreshSession();
            return await apiRequest(path, {
                ...options,
                retryOnUnauthorized: false
            });
        } catch (_) {
            clearSession();
            redirectToIndex();
            throw new Error("Your session expired. Please sign in again with your college ID.");
        }
    }

    if (!response.ok) {
        const message = extractErrorMessage(payload, response.statusText || "Request failed");
        if (response.status === 401 && auth) {
            clearSession();
            redirectToIndex();
        }
        throw new Error(message);
    }

    return payload;
}

export async function fetchPagedCollection(path, query = {}, options = {}) {
    const pageSize = Math.min(Number(options.pageSize || 100), 100);
    let page = 1;
    let totalPages = 1;
    const items = [];

    while (page <= totalPages) {
        const payload = await apiRequest(path, {
            ...options,
            query: {
                ...query,
                page,
                pageSize
            }
        });
        items.push(...asArray(payload?.items));
        totalPages = Math.max(1, Number(payload?.totalPages || 1));
        page += 1;
    }

    return items;
}

export async function login(loginId, password, apiBase) {
    const normalizedBase = setStoredApiBase(apiBase);
    const payload = await apiRequest("/api/auth/login", {
        method: "POST",
        auth: false,
        retryOnUnauthorized: false,
        body: { loginId, password }
    });
    const session = saveSession(payload);
    return {
        ...session,
        apiBase: normalizedBase
    };
}

export async function registerCheck(role, loginId, dob, apiBase) {
    setStoredApiBase(apiBase);
    return await apiRequest("/api/auth/register/check", {
        method: "POST",
        auth: false,
        retryOnUnauthorized: false,
        body: { role, loginId, dob }
    });
}

export async function completeRegistration(registrationToken, password, apiBase) {
    const normalizedBase = setStoredApiBase(apiBase);
    const payload = await apiRequest("/api/auth/register/complete", {
        method: "POST",
        auth: false,
        retryOnUnauthorized: false,
        body: { registrationToken, password }
    });
    const session = saveSession(payload);
    return {
        ...session,
        apiBase: normalizedBase
    };
}

export function requireSession(allowedRoles = []) {
    const session = getSession();
    if (!session?.accessToken) {
        redirectToIndex();
        return null;
    }

    if (allowedRoles.length > 0) {
        const currentRole = normalizeRole(session.role);
        const allowed = allowedRoles.map(function (role) {
            return normalizeRole(role);
        });

        if (!allowed.includes(currentRole)) {
            window.location.href = getRoleHomeHref(session.role);
            return null;
        }
    }

    return session;
}

export function hydrateShell(session, options = {}) {
    const {
        pageTitle = "",
        pageDescription = ""
    } = options;

    document.querySelectorAll("[data-current-user]").forEach(function (node) {
        node.textContent = getSessionDisplayName(session);
    });

    document.querySelectorAll("[data-current-role]").forEach(function (node) {
        node.textContent = getRoleName(session.role);
    });

    document.querySelectorAll("[data-api-base]").forEach(function (node) {
        node.textContent = getApiBaseDisplayValue();
    });

    document.querySelectorAll("[data-home-link]").forEach(function (node) {
        node.setAttribute("href", getRoleHomeHref(session.role));
    });

    document.querySelectorAll("[data-meetings-link]").forEach(function (node) {
        node.setAttribute("href", getMeetingsHref());
    });

    if (pageTitle) {
        document.title = pageTitle;
    }

    if (pageDescription) {
        document.querySelectorAll("[data-page-description]").forEach(function (node) {
            node.textContent = pageDescription;
        });
    }

    attachLogoutHandlers();
}

export function formatDate(value) {
    if (!value) {
        return "--";
    }
    return new Date(value).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
}

export function formatDateTime(value) {
    if (!value) {
        return "--";
    }
    return new Date(value).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}

export function formatCurrency(value) {
    const parsed = Number(value || 0);
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0
    }).format(Number.isFinite(parsed) ? parsed : 0);
}

export function formatNumber(value) {
    const parsed = Number(value || 0);
    return new Intl.NumberFormat("en-IN", {
        maximumFractionDigits: 0
    }).format(Number.isFinite(parsed) ? parsed : 0);
}

export function computeStatusTone(value) {
    const normalized = normalizeText(value).toLowerCase();
    if (["paid", "present", "live", "completed", "active", "joined", "strong", "ready", "clear", "linked"].some(function (token) { return normalized.includes(token); })) {
        return "success";
    }
    if (["pending", "scheduled", "review", "warning", "watch", "upcoming"].some(function (token) { return normalized.includes(token); })) {
        return "warning";
    }
    if (["ended", "absent", "overdue", "denied", "escalated", "unassigned", "danger", "locked", "disabled"].some(function (token) { return normalized.includes(token); })) {
        return "danger";
    }
    return "info";
}

export function renderStatusBadge(label) {
    const safeLabel = escapeHtml(label || "Unknown");
    return '<span class="status-badge ' + computeStatusTone(label) + '">' + safeLabel + "</span>";
}

export function renderEmptyState(message) {
    return '<div class="empty-state"><h4>No data yet</h4><p>' + escapeHtml(message) + "</p></div>";
}

export function renderErrorState(message) {
    return '<div class="empty-state error-state"><h4>Could not load data</h4><p>' + escapeHtml(message) + "</p></div>";
}

export function setLoading(target, label = "Loading data...") {
    if (target) {
        target.innerHTML = '<div class="loading-state">' + escapeHtml(label) + "</div>";
    }
}

export function asArray(value) {
    return Array.isArray(value) ? value : [];
}

export function sortByDateDesc(items, fieldName) {
    return [...asArray(items)].sort(function (left, right) {
        const leftValue = new Date(left?.[fieldName] || 0).getTime();
        const rightValue = new Date(right?.[fieldName] || 0).getTime();
        return rightValue - leftValue;
    });
}

export function toLocalDateTimeInput(value) {
    if (!value) {
        return "";
    }
    const date = new Date(value);
    const pad = function (part) {
        return String(part).padStart(2, "0");
    };
    return date.getFullYear()
        + "-"
        + pad(date.getMonth() + 1)
        + "-"
        + pad(date.getDate())
        + "T"
        + pad(date.getHours())
        + ":"
        + pad(date.getMinutes());
}

export function fromLocalDateTimeInput(value) {
    if (!value) {
        return null;
    }
    return new Date(value).toISOString();
}

export function readQueryParam(name) {
    return new URLSearchParams(window.location.search).get(name);
}
