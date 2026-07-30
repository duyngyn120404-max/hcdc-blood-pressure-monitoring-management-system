/** @odoo-module **/

const ACTIVE_CLASS = "o_medical_active_menu";

function normalizePath(path) {
    return path.replace(/\/+$/, "");
}

function getCurrentMenuId() {
    const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const menuId = hashParams.get("menu_id");
    if (menuId) {
        return menuId;
    }
    const queryParams = new URLSearchParams(window.location.search);
    return queryParams.get("menu_id");
}

function isCurrentMenuLink(link) {
    const sectionId = link.dataset.section || link.querySelector("[data-section]")?.dataset.section;
    const menuId = getCurrentMenuId();
    if (menuId && sectionId === menuId) {
        return true;
    }

    const href = link.getAttribute("href");
    if (!href || href === "#") {
        return false;
    }

    const linkPath = normalizePath(new URL(href, window.location.origin).pathname);
    const currentPath = normalizePath(window.location.pathname);
    return currentPath === linkPath || currentPath.startsWith(`${linkPath}/`);
}

function updateActiveMenu() {
    const links = document.querySelectorAll(
        ".o_main_navbar .o_menu_sections a[href], .o_main_navbar .o_menu_sections button[data-menu-xmlid]"
    );
    for (const link of links) {
        link.classList.toggle(ACTIVE_CLASS, isCurrentMenuLink(link));
    }
}

function scheduleUpdate() {
    window.requestAnimationFrame(updateActiveMenu);
}

const originalPushState = history.pushState;
history.pushState = function pushState(...args) {
    const result = originalPushState.apply(this, args);
    scheduleUpdate();
    return result;
};

const originalReplaceState = history.replaceState;
history.replaceState = function replaceState(...args) {
    const result = originalReplaceState.apply(this, args);
    scheduleUpdate();
    return result;
};

window.addEventListener("popstate", scheduleUpdate);
window.addEventListener("hashchange", scheduleUpdate);
document.addEventListener("click", () => setTimeout(updateActiveMenu, 100), true);

new MutationObserver(scheduleUpdate).observe(document.documentElement, {
    childList: true,
    subtree: true,
});

scheduleUpdate();
