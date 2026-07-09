/** @odoo-module **/

import { registry } from "@web/core/registry";
import { download } from "@web/core/network/download";
import { _t } from "@web/core/l10n/translation";

export const reportNotificationHandler = {
    dependencies: ["bus_service", "notification"],
    start(env, { bus_service, notification }) {
        bus_service.subscribe("report_generation_finished", (payload) => {
            notification.add(_t("Your report '%s' is ready!", payload.file_name), {
                title: _t("Report Generated"),
                type: "success",
                sticky: true,
                buttons: [
                    {
                        name: _t("Open PDF"),
                        onClick: () => {
                            window.open(payload.view_url, "_blank");
                        },
                        primary: true,
                    },
                    {
                        name: _t("Download"),
                        onClick: () => {
                            download({
                                url: payload.download_url,
                                data: {},
                            });
                        },
                    },
                ],
            });
        });

        bus_service.subscribe("report_generation_failed", (payload) => {
            notification.add(_t("Failed to generate report '%s': %s", payload.file_name, payload.error_message), {
                title: _t("Report Generation Failed"),
                type: "danger",
                sticky: true,
            });
        });
    },
};

registry.category("services").add("reportNotificationHandler", reportNotificationHandler);
