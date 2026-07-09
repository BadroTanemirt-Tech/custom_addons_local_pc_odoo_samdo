/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { SearchBar } from "@web/search/search_bar/search_bar";
import { useService } from "@web/core/utils/hooks";
import { onMounted, onWillUnmount, useRef } from "@odoo/owl";
import { CustomDateRangeDialog } from "./custom_date_range_dialog";

const DATE_FIELD = {
    "invoice.management":    "quotation_date",
    "crm.temporary.invoice": "invoice_date",
};

patch(SearchBar.prototype, {

    setup() {
        super.setup(...arguments);
        this.dialogService = useService("dialog");

        if (!DATE_FIELD[this.env.searchModel?.resModel]) return;

        // Bound reference so we can remove the exact same function on unmount
        this._dateRangeClickHandler = () => {
            setTimeout(() => this._tryInject(), 80);
        };

        onMounted(() => {
            // Attach to the SearchBar's own DOM root, not document.
            // When the component unmounts, we remove it — no leaks.
            this.__dateRangeRoot = this.__owl__.bdom?.el?.closest(
                ".o_control_panel, .o_search_bar"
            ) || this.__owl__.bdom?.el;

            if (this.__dateRangeRoot) {
                this.__dateRangeRoot.addEventListener("click", this._dateRangeClickHandler);
            } else {
                // Fallback: use document but clean up on unmount
                document.addEventListener("click", this._dateRangeClickHandler);
                this.__dateRangeUsedDocument = true;
            }
        });

        onWillUnmount(() => {
            // Always clean up — this is what was missing before
            if (this.__dateRangeRoot) {
                this.__dateRangeRoot.removeEventListener("click", this._dateRangeClickHandler);
            }
            if (this.__dateRangeUsedDocument) {
                document.removeEventListener("click", this._dateRangeClickHandler);
            }
            // Remove any injected button so it doesn't linger in the DOM
            document.querySelectorAll(".o_custom_date_range_btn").forEach(el => el.remove());
        });
    },

    _tryInject() {
        if (document.querySelector(".o_custom_date_range_btn")) return;

        const anchor = document.querySelector(".o_add_custom_filter");
        if (!anchor) return;

        const clone = anchor.cloneNode(true);
        clone.classList.add("o_custom_date_range_btn");
        clone.classList.remove("o_add_custom_filter");

        const innerSpan = clone.querySelector("span, .o_menu_item_label");
        if (innerSpan) {
            innerSpan.textContent = "Custom Date Range";
        } else {
            clone.textContent = "Custom Date Range";
        }

        clone.querySelectorAll(".o_navigable_arrow, .fa-caret-right, .o_menu_item_arrow").forEach(el => el.remove());

        clone.addEventListener("mousedown", (e) => {
            e.preventDefault();
            e.stopPropagation();
        });
        clone.addEventListener("click", (e) => {
            e.preventDefault();
            e.stopPropagation();
            this.openCustomDateRangeDialog();
        });

        anchor.insertAdjacentElement("beforebegin", clone);
    },

    openCustomDateRangeDialog() {
        const resModel = this.env.searchModel?.resModel;

        let dateField;
        if (resModel === "invoice.management") {
            dateField = "quotation_date";
        } else if (resModel === "crm.temporary.invoice") {
            dateField = "invoice_date";
        } else {
            return;
        }

        this.dialogService.add(CustomDateRangeDialog, {
            onApply: ({ dateFrom, dateTo }) => {
                this.env.searchModel.createNewFilters([
                    {
                        description: `Date: ${dateFrom} → ${dateTo}`,
                        domain: [
                            [dateField, ">=", dateFrom],
                            [dateField, "<=", dateTo],
                        ],
                    },
                ]);
            },
        });
    },
});