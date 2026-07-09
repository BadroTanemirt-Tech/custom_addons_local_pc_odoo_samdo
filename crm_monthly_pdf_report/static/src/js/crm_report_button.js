/** @odoo-module **/

import { download } from "@web/core/network/download";

/**
 * Global function for downloading monthly CRM report
 * Called from view buttons
 */
window.downloadMonthlyCrmReport = async function(env) {
    try {
        await download({
            url: '/report/pdf/crm_monthly_pdf_report.monthly_report_template',
            data: {},
        });
    } catch (e) {
        env?.services?.notification?.add(
            'Failed to generate report',
            { type: 'danger' }
        );
        console.error('Report download failed:', e);
    }
};
