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

        // Try multiple ways to get session ID
        let sessionId = this.pos.pos_session?.id ||
                       this.pos.session?.id ||
                       this.pos.config?.current_session_id?.[0];

        console.log('[POS Hardware] Initial session ID:', sessionId);

        // If not available yet, wait for data to load
        if (!sessionId) {
            console.log('[POS Hardware] Waiting for POS data to load...');

            // Wait a bit for POS to initialize
            await new Promise(resolve => setTimeout(resolve, 1000));

            // Try again
            sessionId = this.pos.pos_session?.id ||
                       this.pos.session?.id ||
                       this.pos.config?.current_session_id?.[0];

            console.log('[POS Hardware] Session ID after wait:', sessionId);
        }

        if (sessionId) {
            const channelName = `pos.session.${sessionId}`;
            console.log(`[POS Hardware] Session ID: ${sessionId}, Channel: ${channelName}`);
            console.log('[POS Hardware] Bus service:', this.bus);
            console.log('[POS Hardware] Bus methods:', this.bus ? Object.keys(this.bus) : 'null');

            // In Odoo 18, we need to add the channel AND subscribe to the notification type
            try {
                // Method 1: Try addChannel (older API)
                if (typeof this.bus.addChannel === 'function') {
                    this.bus.addChannel(channelName);
                    console.log('[POS Hardware] Added channel via addChannel()');
                }

                // Method 2: Subscribe to the notification type
                if (typeof this.bus.subscribe === 'function') {
                    this.bus.subscribe('weight_reading', (payload) => {
                        console.log('[POS Hardware] Received weight_reading:', payload);
                        this.handleWeight(payload);
                    });
                    console.log('[POS Hardware] Subscribed to weight_reading type');
                }

                // Method 3: Also try addEventListener for generic notifications
                if (typeof this.bus.addEventListener === 'function') {
                    this.bus.addEventListener('notification', ({ detail }) => {
                        console.log('[POS Hardware] Bus notification event:', detail);
                        for (const notification of detail) {
                            if (notification.type === 'weight_reading') {
                                console.log('[POS Hardware] Found weight_reading in notification:', notification);
                                this.handleWeight(notification.payload);
                            }
                        }
                    });
                    console.log('[POS Hardware] Added event listener for notifications');
                }
            } catch (e) {
                console.error('[POS Hardware] Error setting up bus subscription:', e);
            }
        } else {
            console.error('[POS Hardware] No session ID available');
        }
    }

    handleWeight(data) {
        // Debug: Log raw data received
        console.log('[POS Hardware] Raw weight data received:', JSON.stringify(data));

        const previousWeight = this.currentWeight;
        this.currentWeight = data.weight || 0;
        this.isStable = data.stability || false;
        this.unit = data.unit || 'kg';

        console.log(`[POS Hardware] Parsed - Weight: ${this.currentWeight}${this.unit}, isStable: ${this.isStable}, stability field: ${data.stability}`);

        // Show notification for ALL weight changes
        if (this.currentWeight > 0) {
            const weightChanged = Math.abs(previousWeight - this.currentWeight) > 0.005;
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
        console.log('[POS Hardware] Auto-apply check - autoApply:', this.autoApply, 'isStable:', this.isStable, 'weight:', this.currentWeight);

        if (this.autoApply && this.isStable && this.currentWeight > 0) {
            console.log('[POS Hardware] Conditions met, checking for selected line...');

            // Check if there's a selected line with a product that should be weighed
            const order = this.pos?.get_order?.();
            console.log('[POS Hardware] Order:', order);

            const selectedLine = order?.get_selected_orderline?.();
            console.log('[POS Hardware] Selected line:', selectedLine);

            if (selectedLine) {
                // Debug: log the entire selectedLine to understand structure
                console.log('[POS Hardware] Selected line keys:', Object.keys(selectedLine));

                // Try multiple ways to get product
                const product = selectedLine.product || selectedLine.get_product?.() || selectedLine.product_id;
                console.log('[POS Hardware] Product:', product);

                // Check to_weight - try multiple paths
                let shouldWeigh = false;
                if (product) {
                    console.log('[POS Hardware] Product.to_weight:', product.to_weight);
                    console.log('[POS Hardware] Product type:', typeof product);
                    shouldWeigh = product.to_weight === true || product.to_weight === 1;
                }

                // Also check if the line itself has to_weight info
                if (selectedLine.to_weight !== undefined) {
                    console.log('[POS Hardware] Line.to_weight:', selectedLine.to_weight);
                    shouldWeigh = selectedLine.to_weight === true || selectedLine.to_weight === 1;
                }

                if (shouldWeigh) {
                    console.log('[POS Hardware] Auto-applying weight to weighable product');
                    this.applyWeightToSelectedLine();
                } else {
                    console.log('[POS Hardware] Skipping - product not weighable');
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

        console.log(`[POS Hardware] Applied weight ${this.currentWeight}${this.unit} to orderline`);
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
            console.log('[POS Hardware] Service available as window.posHardware');
            console.log('[POS Hardware] Use: window.posHardware.applyWeightToSelectedLine()');
        }

        // Add keyboard shortcut: Ctrl+B to apply weight
        document.addEventListener('keydown', (e) => {
            if (e.ctrlKey && e.key === 'b' && !e.shiftKey && !e.altKey) {
                e.preventDefault();
                console.log('[POS Hardware] Keyboard shortcut triggered (Ctrl+B)');
                service.applyWeightToSelectedLine();
            }
        });
        console.log('[POS Hardware] Keyboard shortcut enabled: Ctrl+B to apply weight');

        return service;
    },
};

registry.category("services").add("pos_hardware", posHardwareService);

console.log('[POS Hardware] Module loaded successfully');
