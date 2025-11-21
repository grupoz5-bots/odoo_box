/** @odoo-module */

import { Component, useState, onWillStart, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";
import { _t } from "@web/core/l10n/translation";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";

/**
 * POS Hardware Service
 *
 * Manages hardware station binding, device status, and weight readings.
 * Critical features:
 * - Session binding on POS session start
 * - Real-time device status monitoring
 * - Weight reading integration with cross-station prevention
 * - Receipt printing via hardware station
 */
export class PosHardwareService {
    constructor(env, { orm, pos, bus_service, notification }) {
        this.env = env;
        this.orm = orm;
        this.pos = pos;
        this.bus = bus_service;
        this.notification = notification;

        this.stationId = null;
        this.stationName = null;
        this.sessionBound = false;
        this.deviceStatus = {
            printer: { status: 'unknown', message: '' },
            scale: { status: 'unknown', message: '' },
        };

        this.weightReading = null;
        this.weightCallback = null;

        // Bus notification handlers
        this.busListeners = [];
    }

    /**
     * Initialize hardware service and bind session to station.
     * Called on POS session load.
     */
    async start() {
        console.log('[POS Hardware] Initializing hardware service...');

        // Load station configuration for this POS config
        await this.loadStationConfig();

        // Bind session to station (critical for cross-station prevention)
        if (this.stationId) {
            await this.bindSession();
            await this.subscribeToEvents();
        } else {
            console.warn('[POS Hardware] No station configured for this POS');
        }
    }

    /**
     * Load station configuration for current POS config.
     */
    async loadStationConfig() {
        try {
            const configId = this.pos.config.id;

            // Find station for this POS config
            const stations = await this.orm.searchRead(
                'pos.hardware.station',
                [['pos_config_id', '=', configId]],
                ['id', 'name', 'status', 'printer_device_id', 'scale_device_id'],
                { limit: 1 }
            );

            if (stations.length > 0) {
                const station = stations[0];
                this.stationId = station.id;
                this.stationName = station.name;

                console.log(`[POS Hardware] Station loaded: ${this.stationName} (ID: ${this.stationId})`);

                // Load device status
                await this.refreshDeviceStatus();
            } else {
                console.warn(`[POS Hardware] No station found for POS config ${configId}`);
            }
        } catch (error) {
            console.error('[POS Hardware] Failed to load station config:', error);
        }
    }

    /**
     * Bind current POS session to this station.
     * CRITICAL: Prevents cross-station transactions.
     */
    async bindSession() {
        try {
            const sessionId = this.pos.pos_session.id;

            const result = await this.orm.call(
                'pos.hardware.station',
                'bind_session',
                [this.stationId, sessionId]
            );

            if (result) {
                this.sessionBound = true;
                console.log(`[POS Hardware] Session ${sessionId} bound to station ${this.stationName}`);

                this.notification.add(
                    _t('Hardware station %s activated', this.stationName),
                    { type: 'success' }
                );
            }
        } catch (error) {
            console.error('[POS Hardware] Session binding failed:', error);
            this.notification.add(
                _t('Failed to bind hardware station: %s', error.message),
                { type: 'danger' }
            );
        }
    }

    /**
     * Unbind session from station on POS close.
     */
    async unbindSession() {
        if (!this.sessionBound || !this.stationId) {
            return;
        }

        try {
            await this.orm.call(
                'pos.hardware.station',
                'unbind_session',
                [this.stationId]
            );

            this.sessionBound = false;
            console.log('[POS Hardware] Session unbound from station');
        } catch (error) {
            console.error('[POS Hardware] Session unbind failed:', error);
        }
    }

    /**
     * Subscribe to bus events (weight readings, device status).
     */
    async subscribeToEvents() {
        const sessionId = this.pos.pos_session.id;
        const channel = `pos.session.${sessionId}`;

        // Weight reading event
        this.bus.addChannel(channel);
        this.bus.addEventListener('notification', ({ detail }) => {
            for (const message of detail) {
                if (message.type === 'weight_reading') {
                    this.handleWeightReading(message.payload);
                }
            }
        });

        console.log(`[POS Hardware] Subscribed to bus channel: ${channel}`);
    }

    /**
     * Handle weight reading from scale.
     */
    handleWeightReading(data) {
        console.log('[POS Hardware] Weight reading received:', data);

        // Validate station matches
        if (data.station_id !== this.stationId) {
            console.warn('[POS Hardware] Weight reading from wrong station, ignoring');
            return;
        }

        this.weightReading = {
            weight: data.weight,
            unit: data.unit,
            stability: data.stability,
            timestamp: data.timestamp,
        };

        // Notify waiting callback
        if (this.weightCallback) {
            this.weightCallback(this.weightReading);
            this.weightCallback = null;
        }

        // Show notification if stable weight
        if (data.stability) {
            this.notification.add(
                _t('Weight: %s %s', data.weight.toFixed(3), data.unit),
                { type: 'info' }
            );
        }
    }

    /**
     * Request weight reading from scale.
     * Opens modal and waits for weight webhook.
     *
     * Returns: Promise<{weight: float, unit: string}> or null if cancelled
     */
    async requestWeight(productName) {
        if (!this.stationId) {
            this.notification.add(
                _t('No hardware station configured'),
                { type: 'warning' }
            );
            return null;
        }

        // Show weight modal
        const result = await this.env.services.popup.add(WeightPopup, {
            title: _t('Weigh Product'),
            productName: productName,
            stationName: this.stationName,
            hardwareService: this,
        });

        return result;
    }

    /**
     * Wait for next weight reading (used by weight modal).
     */
    waitForWeight() {
        return new Promise((resolve) => {
            this.weightCallback = (weightData) => {
                resolve(weightData);
            };

            // Timeout after 60 seconds
            setTimeout(() => {
                if (this.weightCallback) {
                    this.weightCallback = null;
                    resolve(null);
                }
            }, 60000);
        });
    }

    /**
     * Refresh device status from server.
     */
    async refreshDeviceStatus() {
        if (!this.stationId) {
            return;
        }

        try {
            const station = await this.orm.read(
                'pos.hardware.station',
                [this.stationId],
                ['printer_device_id', 'scale_device_id']
            );

            if (station.length === 0) {
                return;
            }

            // Load printer status
            if (station[0].printer_device_id) {
                const printer = await this.orm.read(
                    'pos.hardware.device',
                    [station[0].printer_device_id[0]],
                    ['status', 'last_error_message']
                );

                if (printer.length > 0) {
                    this.deviceStatus.printer = {
                        status: printer[0].status,
                        message: printer[0].last_error_message || '',
                    };
                }
            }

            // Load scale status
            if (station[0].scale_device_id) {
                const scale = await this.orm.read(
                    'pos.hardware.device',
                    [station[0].scale_device_id[0]],
                    ['status', 'last_error_message']
                );

                if (scale.length > 0) {
                    this.deviceStatus.scale = {
                        status: scale[0].status,
                        message: scale[0].last_error_message || '',
                    };
                }
            }

            console.log('[POS Hardware] Device status refreshed:', this.deviceStatus);
        } catch (error) {
            console.error('[POS Hardware] Failed to refresh device status:', error);
        }
    }

    /**
     * Print receipt for order via hardware station.
     */
    async printReceipt(orderId, copies = 1) {
        if (!this.stationId) {
            this.notification.add(
                _t('No hardware station configured'),
                { type: 'warning' }
            );
            return false;
        }

        try {
            const result = await this.orm.call(
                'pos.hardware.receipt',
                'print_receipt',
                [],
                {
                    order_id: orderId,
                    station_id: this.stationId,
                    copies: copies,
                }
            );

            if (result.success) {
                console.log('[POS Hardware] Print job created:', result.job_id);
                this.notification.add(
                    _t('Receipt sent to printer at %s', this.stationName),
                    { type: 'success' }
                );
                return true;
            } else {
                console.error('[POS Hardware] Print failed:', result.message);
                this.notification.add(
                    _t('Print failed: %s', result.message),
                    { type: 'danger' }
                );
                return false;
            }
        } catch (error) {
            console.error('[POS Hardware] Print receipt error:', error);
            this.notification.add(
                _t('Print error: %s', error.message),
                { type: 'danger' }
            );
            return false;
        }
    }

    /**
     * Print test receipt.
     */
    async printTestReceipt() {
        if (!this.stationId) {
            this.notification.add(
                _t('No hardware station configured'),
                { type: 'warning' }
            );
            return;
        }

        try {
            const result = await this.orm.call(
                'pos.hardware.receipt',
                'test_receipt',
                [],
                { station_id: this.stationId }
            );

            if (result.success) {
                this.notification.add(
                    _t('Test receipt sent to printer'),
                    { type: 'success' }
                );
            } else {
                this.notification.add(
                    _t('Test print failed: %s', result.message),
                    { type: 'danger' }
                );
            }
        } catch (error) {
            console.error('[POS Hardware] Test print error:', error);
        }
    }

    /**
     * Get device status for UI display.
     */
    getDeviceStatus(deviceType) {
        return this.deviceStatus[deviceType] || { status: 'unknown', message: '' };
    }

    /**
     * Cleanup on service destruction.
     */
    async destroy() {
        await this.unbindSession();
    }
}

export const posHardwareService = {
    dependencies: ["orm", "pos", "bus_service", "notification"],
    async start(env, deps) {
        const service = new PosHardwareService(env, deps);
        await service.start();
        return service;
    },
};

registry.category("services").add("pos_hardware", posHardwareService);


/**
 * Weight Popup Component
 *
 * Shows real-time weight readings from scale.
 * Displays which station to use (cross-station prevention).
 */
export class WeightPopup extends Component {
    static template = "pos_hardware.WeightPopup";
    static props = {
        title: String,
        productName: String,
        stationName: String,
        hardwareService: Object,
        close: Function,
    };

    setup() {
        this.state = useState({
            weight: null,
            unit: 'kg',
            stability: false,
            waiting: true,
        });

        onMounted(async () => {
            // Start listening for weight readings
            this.waitForWeight();
        });
    }

    async waitForWeight() {
        const weightData = await this.props.hardwareService.waitForWeight();

        if (weightData) {
            this.state.weight = weightData.weight;
            this.state.unit = weightData.unit;
            this.state.stability = weightData.stability;
            this.state.waiting = false;
        } else {
            // Timeout
            this.state.waiting = false;
        }
    }

    confirm() {
        if (this.state.weight && this.state.stability) {
            this.props.close({
                confirmed: true,
                payload: {
                    weight: this.state.weight,
                    unit: this.state.unit,
                },
            });
        }
    }

    cancel() {
        this.props.close({ confirmed: false });
    }

    get displayWeight() {
        if (this.state.weight === null) {
            return '---';
        }
        return `${this.state.weight.toFixed(3)} ${this.state.unit}`;
    }

    get statusClass() {
        if (this.state.waiting) {
            return 'text-muted';
        }
        if (this.state.stability) {
            return 'text-success';
        }
        return 'text-warning';
    }

    get statusMessage() {
        if (this.state.waiting) {
            return _t('Waiting for weight reading...');
        }
        if (this.state.stability) {
            return _t('Weight stable - ready to confirm');
        }
        return _t('Weight unstable - please stabilize');
    }
}


/**
 * Device Status Widget
 *
 * Shows printer and scale status in POS header.
 */
export class DeviceStatusWidget extends Component {
    static template = "pos_hardware.DeviceStatusWidget";

    setup() {
        this.hardwareService = useService("pos_hardware");
        this.state = useState({
            printerStatus: 'unknown',
            scaleStatus: 'unknown',
        });

        onMounted(() => {
            this.updateStatus();
            // Refresh every 30 seconds
            this.statusInterval = setInterval(() => {
                this.updateStatus();
            }, 30000);
        });

        onWillUnmount(() => {
            if (this.statusInterval) {
                clearInterval(this.statusInterval);
            }
        });
    }

    async updateStatus() {
        await this.hardwareService.refreshDeviceStatus();
        this.state.printerStatus = this.hardwareService.getDeviceStatus('printer').status;
        this.state.scaleStatus = this.hardwareService.getDeviceStatus('scale').status;
    }

    getStatusIcon(status) {
        switch (status) {
            case 'online': return '🟢';
            case 'offline': return '🔴';
            case 'error': return '🟠';
            default: return '⚪';
        }
    }

    get stationName() {
        return this.hardwareService.stationName || _t('No Station');
    }

    async testPrint() {
        await this.hardwareService.printTestReceipt();
    }
}


/**
 * Extend POS models to integrate hardware functionality
 */
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { Order } from "@point_of_sale/app/store/models";
import { patch } from "@web/core/utils/patch";

// Patch PosStore to initialize hardware service
patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        // Hardware service is automatically initialized via service registry
    },
});

// Patch Order to support hardware printing
patch(Order.prototype, {
    async printReceipt() {
        // Get hardware service
        const hardwareService = this.env.services.pos_hardware;

        if (hardwareService && hardwareService.sessionBound) {
            // Print via hardware station
            const printed = await hardwareService.printReceipt(this.id);
            if (printed) {
                return true;
            }
        }

        // Fallback to standard printing
        return await super.printReceipt(...arguments);
    },
});

/**
 * Patch ProductScreen to handle weight-based products
 */
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";

patch(ProductScreen.prototype, {
    async _onClickProduct(product) {
        // Check if product requires weighing
        if (product.to_weight) {
            const hardwareService = this.env.services.pos_hardware;

            if (!hardwareService || !hardwareService.sessionBound) {
                // No hardware service, use manual entry
                await super._onClickProduct(...arguments);
                return;
            }

            // Request weight from scale
            const result = await hardwareService.requestWeight(product.display_name);

            if (result && result.confirmed) {
                const weight = result.payload.weight;

                // Add product to cart with weight as quantity
                const order = this.pos.get_order();
                const options = {
                    quantity: weight,
                    merge: false,
                };

                await order.add_product(product, options);
                return;
            } else {
                // User cancelled or timeout - fallback to manual entry
                await super._onClickProduct(...arguments);
                return;
            }
        }

        // Standard product (not weight-based)
        await super._onClickProduct(...arguments);
    },
});
