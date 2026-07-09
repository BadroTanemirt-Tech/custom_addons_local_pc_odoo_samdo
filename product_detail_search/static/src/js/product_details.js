/** @odoo-module **/

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useBarcodeReader } from "@point_of_sale/app/barcode/barcode_reader_hook";
import { useService } from "@web/core/utils/hooks";

export class ProductDetails extends Component {
    static template = "product_detail_search.ProductDetails";

    setup() {
        super.setup();
        this.pos = usePos();
        this.orm = useService("orm");

        useBarcodeReader({
            reference: this._referenceProductAction.bind(this),
        });

        this.product_details = this.props.product_details || false;
    }

    _referenceProductAction(code) {
        const self = this;
        this.orm.call("product.template", "product_detail_search", ["", code]).then(function(result) {
            if (result == false) {
                self.pos.showScreen('ProductDetails', {
                    'product_details': false,
                });
            } else {
                self.pos.showScreen('ProductDetails', {
                    'product_details': result,
                });
            }
        });
    }

    back() {
        this.pos.showScreen('FindProductScreen');
    }
}

registry.category("pos_screens").add("ProductDetails", ProductDetails);