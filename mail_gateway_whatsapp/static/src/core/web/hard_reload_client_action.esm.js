/** @odoo-module **/

import { registry } from "@web/core/registry";
import { browser } from "@web/core/browser/browser";

/**
 * Client action to perform hard reload (like Ctrl + Shift + R)
 * This clears cache and reloads the page completely
 */
function hardReload(env, action) {
    const url = action.params?.url;
    
    // Add cache-busting timestamp to force fresh load (hard reload)
    const timestamp = new Date().getTime();
    
    if (url) {
        // Add cache-busting parameter to URL
        const separator = url.includes("?") ? "&" : "?";
        const cacheBustUrl = `${url}${separator}_nocache=${timestamp}`;
        
        // Use location.replace to force hard reload (bypasses cache)
        // This is equivalent to Ctrl + Shift + R
        browser.location.replace(cacheBustUrl);
    } else {
        // Hard reload current page with cache-busting
        const currentUrl = browser.location.href;
        const separator = currentUrl.includes("?") ? "&" : "?";
        const hash = browser.location.hash || "";
        const urlWithoutHash = currentUrl.split("#")[0];
        const cacheBustUrl = `${urlWithoutHash}${separator}_nocache=${timestamp}${hash}`;
        
        // Use replace to force hard reload
        browser.location.replace(cacheBustUrl);
    }
}

registry.category("actions").add("hard_reload", hardReload);

