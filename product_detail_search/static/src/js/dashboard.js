/** @odoo-module */

import { registry } from '@web/core/registry';
const { Component, useState } = owl;
import { useService } from "@web/core/utils/hooks";

class ProductDetailSearchReferenceDashboard extends Component {
    setup() {
        this.action = useService("action");
        this.rpc = this.env.services.rpc;
        this.action = useService("action");
        this.orm = useService("orm");
        this.state = useState({
            product_details: [],
            reference_value: "",
        });
        this.typed_into = false;
    }

    onProductKeypress(e) {
        this.typed_into = true;
    }

    change_product_reference(e) {
        const self = this;
        this.state.reference_value = e.target.value;
        if (this.typed_into) {
            this.orm.call("product.template", "product_detail_search", ["", self.state.reference_value]).then(function(result) {
                if (result != false) {
                    self.state.product_details = result;
                } else {
                    self.state.product_details = [];
                }
            });
            this.typed_into = false;
        }
    }
}

ProductDetailSearchReferenceDashboard.template = 'CustomDashBoardFindProduct';
registry.category("actions").add("product_detail_search.reference_action", ProductDetailSearchReferenceDashboard);