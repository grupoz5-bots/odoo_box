/** @odoo-module */

import { Component } from "@odoo/owl";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { useService } from "@web/core/utils/hooks";

/**
 * Apply Weight Button Component
 * Adds a button to the POS interface to manually apply scale weight to selected product
 */
export class ApplyWeightButton extends Component {
    static template = "pos_hardware.ApplyWeightButton";

    setup() {
        this.posHardware = useService("pos_hardware");
    }

    async applyWeight() {
        const result = this.posHardware.applyWeightToSelectedLine();
        if (!result) {
            // Error notifications are already shown by the service
            console.log('[Apply Weight] Failed to apply weight');
        }
    }
}

// Add button to ProductScreen control buttons
ProductScreen.addControlButton({
    component: ApplyWeightButton,
    position: ['before', 'SetPricelistButton'],
});

console.log('[POS Hardware] Apply Weight button registered');
