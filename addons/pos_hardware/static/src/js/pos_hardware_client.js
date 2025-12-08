/** @odoo-module */

import { registry } from "@web/core/registry";

/**
 * POS Hardware Service - Scale Integration
 * Listens for weight readings and provides weight application functionality
 */
class PosHardwareService {
    constructor(env, { bus_service, notification, pos }) {
        this.env = env;
        this.bus = bus_service;
        this.notification = notification;
        this.pos = pos;
        this.currentWeight = 0;
        this.isStable = false;
        this.unit = 'kg';
        this.autoApply = true; // Auto-apply weight when product is selected (enabled by default)
    }

    async start() {
        console.log('[POS Hardware] Service started');

        // Get session ID
        let sessionId = this.pos.pos_session?.id ||
                       this.pos.session?.id ||
                       this.pos.config?.current_session_id?.[0];

        // If not available yet, wait for data to load
        if (!sessionId) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            sessionId = this.pos.pos_session?.id ||
                       this.pos.session?.id ||
                       this.pos.config?.current_session_id?.[0];
        }

        if (sessionId) {
            const channelName = `pos.session.${sessionId}`;
            console.log(`[POS Hardware] Connected to session ${sessionId}`);

            try {
                // Add channel and subscribe to weight notifications
                if (typeof this.bus.addChannel === 'function') {
                    this.bus.addChannel(channelName);
                }

                if (typeof this.bus.subscribe === 'function') {
                    this.bus.subscribe('weight_reading', (payload) => {
                        this.handleWeight(payload);
                    });
                }

                if (typeof this.bus.addEventListener === 'function') {
                    this.bus.addEventListener('notification', ({ detail }) => {
                        for (const notification of detail) {
                            if (notification.type === 'weight_reading') {
                                this.handleWeight(notification.payload);
                            }
                        }
                    });
                }
            } catch (e) {
                console.error('[POS Hardware] Error setting up bus subscription:', e);
            }
        } else {
            console.error('[POS Hardware] No session ID available');
        }
    }

    handleWeight(data) {
        const previousWeight = this.currentWeight;
        this.currentWeight = data.weight || 0;
        this.isStable = data.stability || false;
        this.unit = data.unit || 'kg';

        // Show notification for weight changes
        if (this.currentWeight > 0) {
            const statusText = this.isStable ? '✓ Stable' : '⏳ Reading...';

            this.notification.add(
                `Scale: ${this.currentWeight.toFixed(3)} ${this.unit} ${statusText}`,
                {
                    type: this.isStable ? 'success' : 'info',
                    title: 'Weight Reading',
                    sticky: false
                }
            );
        }

        // Auto-apply if enabled and weight is stable
        if (this.autoApply && this.isStable && this.currentWeight > 0) {
            const order = this.pos?.get_order?.();
            const selectedLine = order?.get_selected_orderline?.();

            if (selectedLine) {
                try {
                    const product = selectedLine.product || selectedLine.get_product?.() || selectedLine.product_id;

                    if (product) {
                        const toWeight = product.to_weight;
                        const shouldWeigh = toWeight === true || toWeight === 1 || toWeight === '1';

                        if (shouldWeigh) {
                            this.applyWeightToSelectedLine();
                        }
                    }
                } catch (e) {
                    console.error('[POS Hardware] Error in auto-apply:', e);
                }
            }
        }
    }

    getWeight() {
        return {
            weight: this.currentWeight,
            stable: this.isStable,
            unit: this.unit
        };
    }

    /**
     * Apply current weight to selected orderline
     * This is the main function to use weight from scale
     */
    applyWeightToSelectedLine() {
        if (!this.pos) {
            console.error('[POS Hardware] POS service not available');
            return false;
        }

        const order = this.pos.get_order();
        if (!order) {
            this.notification.add('No active order', { type: 'warning' });
            return false;
        }

        const selectedLine = order.get_selected_orderline();
        if (!selectedLine) {
            this.notification.add('No product selected', { type: 'warning' });
            return false;
        }

        if (!this.isStable) {
            this.notification.add('Weight not stable - please wait', { type: 'warning' });
            return false;
        }

        if (this.currentWeight <= 0) {
            this.notification.add('No weight detected on scale', { type: 'warning' });
            return false;
        }

        // Apply the weight as quantity
        selectedLine.set_quantity(this.currentWeight);

        this.notification.add(
            `Applied weight: ${this.currentWeight.toFixed(3)} ${this.unit}`,
            {
                type: 'success',
                title: 'Weight Applied'
            }
        );

        return true;
    }

    /**
     * Enable/disable auto-apply weight to new products
     */
    setAutoApply(enabled) {
        this.autoApply = enabled;
        console.log(`[POS Hardware] Auto-apply weight: ${enabled}`);
    }
}

const posHardwareService = {
    dependencies: ["bus_service", "notification", "pos"],
    async start(env, deps) {
        const service = new PosHardwareService(env, deps);
        await service.start();

        // Make service globally accessible for console testing
        if (!window.posHardware) {
            window.posHardware = service;
        }

        // Add keyboard shortcut: Ctrl+B to apply weight
        document.addEventListener('keydown', (e) => {
            if (e.ctrlKey && e.key === 'b' && !e.shiftKey && !e.altKey) {
                e.preventDefault();
                service.applyWeightToSelectedLine();
            }
        });

        console.log('[POS Hardware] Ready - Ctrl+B to apply weight');

        return service;
    },
};

registry.category("services").add("pos_hardware", posHardwareService);
