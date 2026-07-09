/** @odoo-module **/

//console.log("🎯 CRM Kanban Color System - Fixed Version with Fallback");

import { KanbanRecord } from "@web/views/kanban/kanban_record";
import { KanbanRenderer } from "@web/views/kanban/kanban_renderer";
import { patch } from "@web/core/utils/patch";
import { onMounted, onPatched, onWillUnmount } from "@odoo/owl";

const SIMPLE_STAGE_TIMER_INTERVAL = 1000;
// Optimize: Reduce color refresh frequency to improve performance
const COLOR_REFRESH_INTERVAL = 5000; // 5 seconds instead of 1 second

function formatSimpleDuration(seconds) {
    const safeSeconds = Math.max(parseInt(seconds || 0, 10), 0);
    if (!safeSeconds) {
        return "00:00:00";
    }
    const days = Math.floor(safeSeconds / 86400);
    const hours = Math.floor((safeSeconds % 86400) / 3600);
    const minutes = Math.floor((safeSeconds % 3600) / 60);
    const secs = Math.floor(safeSeconds % 60);
    const pad = (val) => val.toString().padStart(2, "0");
    if (days) {
        return `${days}d ${pad(hours)}:${pad(minutes)}:${pad(secs)}`;
    }
    return `${pad(hours)}:${pad(minutes)}:${pad(secs)}`;
}

function calculateColorFromTimeInStage(data) {
    const now = new Date();
    const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : '';
    
    if (!stageName) return null;
    
    const excludedStages = ['Won', 'Lost', 'WON', 'LOST'];
    if (excludedStages.includes(stageName)) return null;
    
    let referenceDate = null;
    
    if (data.stage_entry_date) {
        referenceDate = new Date(data.stage_entry_date);
        //console.log(`📅 Using stage_entry_date for ${data.name}: ${data.stage_entry_date}`);
    } else if (data.create_date) {
        referenceDate = new Date(data.create_date);
        //console.log(`⚠️ Using create_date as fallback for ${data.name}: ${data.create_date}`);
    } else {
        //console.log(`❌ No valid date for ${data.name}`);
        return null;
    }
    
    const timeInStage = now - referenceDate;
    const hoursInStage = timeInStage / (1000 * 60 * 60);
    
    //console.log(`⏱️ ${data.name} in ${stageName} for ${hoursInStage.toFixed(2)} hours`);
    
    let timeLimitHours = null;
    
    if (stageName === 'New Lead') {
        timeLimitHours = 24; // 1 day
    } else if (stageName === 'Needs Identification') {
        timeLimitHours = 48; // 2 days
    } else if (stageName === 'Vendor Sourcing') {
        timeLimitHours = 24; // 1 day
    } else if (stageName === 'Proposal Sent') {
        timeLimitHours = 24; // 1 day
    } else if (stageName === 'Waiting for Response') {
        if (!data.call_1_done) {
            timeLimitHours = 24; // 1 day
        } else if (data.call_1_done && !data.call_2_done) {
            const call1Date = data.call_1_pressed_date ? new Date(data.call_1_pressed_date) : null;
            if (call1Date) {
                const timeSinceCall1 = now - call1Date;
                const hoursSinceCall1 = timeSinceCall1 / (1000 * 60 * 60);
                timeLimitHours = 24;
                return getColorByPercentage(hoursSinceCall1, timeLimitHours, data.name);
            }
        } else if (data.call_1_done && data.call_2_done && !data.call_3_done) {
            const call2Date = data.call_2_pressed_date ? new Date(data.call_2_pressed_date) : null;
            if (call2Date) {
                const timeSinceCall2 = now - call2Date;
                const hoursSinceCall2 = timeSinceCall2 / (1000 * 60 * 60);
                timeLimitHours = 48; // 2 days
                return getColorByPercentage(hoursSinceCall2, timeLimitHours, data.name);
            }
        } else if (data.call_1_done && data.call_2_done && data.call_3_done) {
            const call3Date = data.call_3_pressed_date ? new Date(data.call_3_pressed_date) : null;
            if (call3Date) {
                const timeSinceCall3 = now - call3Date;
                const hoursSinceCall3 = timeSinceCall3 / (1000 * 60 * 60);
                timeLimitHours = 72; // 3 days
                return getColorByPercentage(hoursSinceCall3, timeLimitHours, data.name);
            }
        }
    }
    
    if (!timeLimitHours) {
        //console.log(`⚠️ No time limit defined for ${data.name} in ${stageName}`);
        return null;
    }
    
    return getColorByPercentage(hoursInStage, timeLimitHours, data.name);
}

function getColorByPercentage(elapsedHours, limitHours, name) {
    const percentage = (elapsedHours / limitHours) * 100;
    
    //console.log(`📊 ${name}: ${percentage.toFixed(2)}% of time limit`);
    
    if (percentage >= 100) {
        //console.log(`🔴 ${name}: Overdue (>100%)`);
        return 'red';
    } else if (percentage >= 75) {
        //console.log(`🔴 ${name}: Red (75-100%)`);
        return 'red';
    } else if (percentage >= 50) {
        //console.log(`🟠 ${name}: Orange (50-75%)`);
        return 'orange';
    } else if (percentage >= 0) {
        //console.log(`🟡 ${name}: Yellow (0-50%)`);
        return 'yellow';
    }
    
    return null;
}

patch(KanbanRecord.prototype, {
    setup() {
        super.setup();
        this._simpleTimerIntervals = [];

        onMounted(() => {
            this.applyColorClass();
            this.initializeSimpleStageTimers();
            // Start auto-refresh for colors
            this.startColorAutoRefresh();
        });

        onPatched(() => {
            // Use requestAnimationFrame to batch DOM updates and improve performance
            requestAnimationFrame(() => {
                this.applyColorClass();
                this.initializeSimpleStageTimers();
            });
        });

        onWillUnmount(() => {
            this.clearSimpleStageTimers();
            this.stopColorAutoRefresh();
        });
    },

    clearSimpleStageTimers() {
        if (this._simpleTimerIntervals && this._simpleTimerIntervals.length) {
            this._simpleTimerIntervals.forEach((intervalId) => clearInterval(intervalId));
        }
        this._simpleTimerIntervals = [];
    },
    
    startColorAutoRefresh() {
        // Refresh colors periodically to update based on elapsed time
        // Optimized: Use longer interval to reduce CPU usage
        if (this._colorRefreshInterval) {
            clearInterval(this._colorRefreshInterval);
        }
        // Only refresh if card is visible and not in excluded stage
        const record = this.props.record;
        if (record?.data) {
            const data = record.data;
            const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : data.stage_id;
            const excludedStages = ['Won', 'Lost', 'WON', 'LOST'];
            if (excludedStages.includes(stageName)) {
                // Don't start refresh for Won/Lost stages
                return;
            }
        }
        this._colorRefreshInterval = setInterval(() => {
            // Only refresh if element is still in DOM
            if (this.rootRef?.el && document.contains(this.rootRef.el)) {
                this.applyColorClass();
            } else {
                // Clean up if element removed
                this.stopColorAutoRefresh();
            }
        }, COLOR_REFRESH_INTERVAL); // Refresh every 5 seconds for better performance
    },
    
    stopColorAutoRefresh() {
        if (this._colorRefreshInterval) {
            clearInterval(this._colorRefreshInterval);
            this._colorRefreshInterval = null;
        }
    },

    initializeSimpleStageTimers() {
        this.clearSimpleStageTimers();

        const rootEl = this.rootRef && this.rootRef.el;
        if (!rootEl) {
            return;
        }
        
        // Exclude Won/Lost stages
        const record = this.props.record;
        if (record?.data) {
            const data = record.data;
            const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : data.stage_id;
            const excludedStages = ['Won', 'Lost', 'WON', 'LOST'];
            if (excludedStages.includes(stageName)) {
                // Don't initialize timer for Won/Lost stages
                return;
            }
        }

        const timerContainers = rootEl.querySelectorAll(".o_stage_timer_simple");
        timerContainers.forEach((container) => {
            const valueEl = container.querySelector(".o_stage_timer_simple_value");
            if (!valueEl) {
                return;
            }
            let secondsLeft = parseInt(container.dataset.secondsLeft || "0", 10);
            if (secondsLeft <= 0) {
                // If already expired, show "Expired" and don't start timer
                valueEl.textContent = "Expired";
                return;
            }

            // initial render based on current value from backend
            valueEl.textContent = formatSimpleDuration(secondsLeft);

            const intervalId = setInterval(() => {
                // Check if element still exists
                if (!document.contains(valueEl)) {
                    clearInterval(intervalId);
                    return;
                }
                secondsLeft -= 1;
                if (secondsLeft <= 0) {
                    secondsLeft = 0;
                    valueEl.textContent = "Expired";
                    clearInterval(intervalId);
                } else {
                    valueEl.textContent = formatSimpleDuration(secondsLeft);
                }
                // Update the data attribute for color calculation
                container.dataset.secondsLeft = secondsLeft.toString();
                // Trigger color update when timer changes (throttled to avoid excessive calls)
                // Only update color when timer expires or every 5 seconds
                if (secondsLeft <= 0 || secondsLeft % 5 === 0) {
                    requestAnimationFrame(() => {
                        this.applyColorClass();
                    });
                }
            }, SIMPLE_STAGE_TIMER_INTERVAL);

            this._simpleTimerIntervals.push(intervalId);
        });
    },

    applyColorClass() {
        const record = this.props.record;
        if (!record?.data) return;
        
        const data = record.data;
        const rootEl = this.rootRef?.el;
        
        if (!rootEl || !document.contains(rootEl)) {
            // Element not in DOM, skip processing
            return;
        }
        
        // Cache check: Skip if data hasn't changed (optimization)
        const cacheKey = `${data.id}_${data.stage_entry_date}_${data.is_overdue}_${data.card_color_state}`;
        if (this._lastColorCacheKey === cacheKey && this._lastColorCacheTime && (Date.now() - this._lastColorCacheTime) < 2000) {
            // Skip if same data and less than 2 seconds passed
            return;
        }
        this._lastColorCacheKey = cacheKey;
        this._lastColorCacheTime = Date.now();
        
        // Exclude Won/Lost stages
        const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : data.stage_id;
        const excludedStages = ['Won', 'Lost', 'WON', 'LOST'];
        if (excludedStages.includes(stageName)) {
            // Remove any color classes and inline styles for Won/Lost stages
            rootEl.classList.remove(
                'oe_kanban_card_yellow',
                'oe_kanban_card_orange', 
                'oe_kanban_card_red',
                'oe_kanban_card_danger'
            );
            rootEl.style.backgroundColor = '';
            rootEl.style.borderLeft = '';
            rootEl.style.borderLeftColor = '';
            // Remove overdue warning if exists
            const warningDiv = rootEl.querySelector('.bg-danger-light');
            if (warningDiv) {
                warningDiv.remove();
            }
            return;
        }
        
        // Calculate current time percentage for real-time color updates
        const now = new Date();
        let timePercentage = null;
        let isOverdue = false;
        
        if (data.stage_entry_date) {
            const entryDate = new Date(data.stage_entry_date);
            const timeInStage = now - entryDate;
            const elapsedSeconds = timeInStage / 1000;
            
            // Try to get time limit from backend (stage_timer_seconds_total) - this is the most accurate
            let totalSeconds = null;
            
            // First priority: use stage_timer_seconds_total from backend (most accurate)
            if (data.stage_timer_seconds_total !== undefined && data.stage_timer_seconds_total !== null && data.stage_timer_seconds_total > 0) {
                totalSeconds = data.stage_timer_seconds_total;
            }
            // Second priority: for Waiting Purchase, calculate from timer data
            else if (data.stage_timer_seconds_left !== undefined && data.stage_timer_seconds_left !== null) {
                const remainingSeconds = Math.max(data.stage_timer_seconds_left, 0);
                // Calculate total time limit from elapsed time + remaining time
                totalSeconds = elapsedSeconds + remainingSeconds;
            }
            // Third priority: try to get from DOM (for Waiting Purchase stage)
            else {
                const rootEl = this.rootRef?.el;
                if (rootEl) {
                    const timerContainer = rootEl.querySelector(".o_stage_timer_simple");
                    if (timerContainer && timerContainer.dataset.secondsLeft) {
                        const remainingSeconds = parseInt(timerContainer.dataset.secondsLeft, 10);
                        if (remainingSeconds >= 0) {
                            totalSeconds = elapsedSeconds + remainingSeconds;
                        }
                    }
                }
            }
            
            // Fallback: use default time limits by stage name (for old stages without config)
            if (!totalSeconds || totalSeconds <= 0) {
                const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : data.stage_id;
                let timeLimitHours = null;
                
                if (stageName === 'New Lead') {
                    timeLimitHours = 24;
                } else if (stageName === 'Needs Identification') {
                    timeLimitHours = 48;
                } else if (stageName === 'Vendor Sourcing') {
                    timeLimitHours = 24;
                } else if (stageName === 'Proposal Sent') {
                    timeLimitHours = 24;
                } else if (stageName === 'Waiting Purchase') {
                    // Default for Waiting Purchase: 5 minutes
                    timeLimitHours = 5 / 60;
                }
                
                if (timeLimitHours) {
                    totalSeconds = timeLimitHours * 3600;
                }
            }
            
            if (totalSeconds && totalSeconds > 0) {
                timePercentage = (elapsedSeconds / totalSeconds) * 100;
                isOverdue = timePercentage >= 100;
            }
        }
        
        // Remove all color classes
        rootEl.classList.remove(
            'oe_kanban_card_yellow',
            'oe_kanban_card_orange', 
            'oe_kanban_card_red',
            'oe_kanban_card_danger'
        );
        
        // Remove inline styles if exists
        rootEl.style.backgroundColor = '';
        rootEl.style.borderLeft = '';
        rootEl.style.borderLeftColor = '';
        
        let colorClass = null;
        let customColorCode = null;
        let logMessage = '';
        
        // Use real-time calculated values if available, otherwise fall back to backend values
        const currentIsOverdue = isOverdue || data.is_overdue;
        let currentColorState = null;
        
        // Calculate color state from real-time percentage if available
        // Use configurable thresholds from custom_colors_json if available
        let yellowThreshold = 50.0;
        let orangeThreshold = 75.0;
        let redThreshold = 100.0;
        
        // Try to get thresholds from custom_colors_json
        if (data.custom_colors_json) {
            try {
                const parsedColors = JSON.parse(data.custom_colors_json);
                if (parsedColors.yellow_threshold !== undefined) {
                    yellowThreshold = parseFloat(parsedColors.yellow_threshold);
                }
                if (parsedColors.orange_threshold !== undefined) {
                    orangeThreshold = parseFloat(parsedColors.orange_threshold);
                }
                if (parsedColors.red_threshold !== undefined) {
                    redThreshold = parseFloat(parsedColors.red_threshold);
                }
            } catch (e) {
                console.warn(`⚠️ Failed to parse thresholds from custom_colors_json for ${data.name}:`, e);
            }
        }
        
        // Calculate color state using configurable thresholds
        if (timePercentage !== null) {
            // Red: >= orange_threshold (e.g., 50%) but < red_threshold (100%)
            // When >= red_threshold (100%), it's overdue (handled by is_overdue flag)
            if (timePercentage >= orangeThreshold) {
                currentColorState = 'red';
            } 
            // Orange: >= yellow_threshold (e.g., 25%) but < orange_threshold (e.g., 50%)
            else if (timePercentage >= yellowThreshold) {
                currentColorState = 'orange';
            } 
            // Yellow: > 0% but < yellow_threshold (e.g., 25%)
            else if (timePercentage > 0) {
                currentColorState = 'yellow';
            }
        } else if (data.card_color_state && data.card_color_state !== 'normal' && data.card_color_state !== false && data.card_color_state !== '') {
            currentColorState = data.card_color_state;
        }
        
        // Show/hide overdue warning message dynamically
        const warningDiv = rootEl.querySelector('.bg-danger-light');
        if (currentIsOverdue) {
            // Show warning if overdue
            if (!warningDiv) {
                const warningElement = document.createElement('div');
                warningElement.className = 'bg-danger-light p-2 text-center';
                warningElement.innerHTML = '<i class="fa fa-exclamation-triangle me-1"></i> TimeOver For This Opportunity in This Stage';
                // Insert at the end of the card (bottom) to match XML structure
                rootEl.appendChild(warningElement);
            }
            colorClass = 'oe_kanban_card_danger';
            logMessage = `🔴 DANGER (Overdue): ${data.name}`;
        } else {
            // Hide warning if not overdue
            if (warningDiv) {
                warningDiv.remove();
            }
            
            if (currentColorState) {
                colorClass = `oe_kanban_card_${currentColorState}`;
                
                // Get custom color based on currentColorState (for real-time updates)
                // Use custom_colors_json from backend if available, otherwise use defaults
                let customColors = {
                    'yellow': '#FFC107',
                    'orange': '#FF9800',
                    'red': '#F44336'
                };
                
                // Try to parse custom_colors_json
                if (data.custom_colors_json) {
                    try {
                        const parsedColors = JSON.parse(data.custom_colors_json);
                        customColors = {
                            'yellow': parsedColors.yellow || '#FFC107',
                            'orange': parsedColors.orange || '#FF9800',
                            'red': parsedColors.red || '#F44336'
                        };
                        //console.log(`🎨 Custom colors JSON received for ${data.name}:`, customColors);
                    } catch (e) {
                        //console.warn(`⚠️ Failed to parse custom_colors_json for ${data.name}:`, e);
                    }
                }
                
                // Use the color for the current state (for real-time updates)
                customColorCode = customColors[currentColorState];
                
                // Fallback: if custom colors not available, use card_color_code from backend
                if (!customColorCode && data.card_color_code && data.card_color_state === currentColorState) {
                    customColorCode = data.card_color_code;
                }
                
                // Determine source for logging
                const hasCustomColors = data.custom_colors_json && data.custom_colors_json !== '{"yellow":"#FFC107","orange":"#FF9800","red":"#F44336"}';
                const colorSource = hasCustomColors ? 'Custom' : 'Default';
                
                if (customColorCode) {
                    //console.log(`🎨 Using color code for ${data.name}: ${customColorCode} (State: ${currentColorState}, Source: ${colorSource})`);
                } else {
                    //console.log(`⚠️ No custom color code for ${data.name} (State: ${currentColorState}), will use default`);
                }
                
                const emoji = {
                    'yellow': '🟡',
                    'orange': '🟠',
                    'red': '🔴'
                };
                const timeSource = timePercentage !== null ? 'Real-time' : 'Backend';
                logMessage = `${emoji[currentColorState] || '⚪'} ${currentColorState.toUpperCase()} (${timeSource}): ${data.name}, Code: ${customColorCode || 'default'}`;
            } else {
                // Fallback: calculate color from time in stage
                const calculatedColor = calculateColorFromTimeInStage(data);
                
                if (calculatedColor) {
                    colorClass = `oe_kanban_card_${calculatedColor}`;
                    const emoji = {
                        'yellow': '🟡',
                        'orange': '🟠',
                        'red': '🔴'
                    };
                    logMessage = `${emoji[calculatedColor]} ${calculatedColor.toUpperCase()} (Calculated): ${data.name}`;
                } else {
                    const stageName = Array.isArray(data.stage_id) ? data.stage_id[1] : '';
                    const excludedStages = ['Won', 'Lost', 'WON', 'LOST'];
                    
                    if (excludedStages.includes(stageName)) {
                        logMessage = `⚪ NO COLOR (Excluded stage): ${data.name} - ${stageName}`;
                    } else {
                        logMessage = `⚠️ Could not calculate color for ${data.name} in stage ${stageName}`;
                    }
                }
            }
        }
        
        // Apply custom color code if available (overrides CSS class color)
        if (customColorCode) {
            // Don't add color class when using custom color to avoid CSS conflicts
            // Apply as border-left color for better visibility (use !important to override any CSS)
            rootEl.style.setProperty('border-left', `4px solid ${customColorCode}`, 'important');
            // Apply as background color with opacity (use !important to override any CSS)
            rootEl.style.setProperty('background-color', this.hexToRgba(customColorCode, 0.1), 'important');
            //onsole.log(`✅ Applied custom color ${customColorCode} to ${data.name} (border-left and background)`);
        } else if (colorClass) {
            // Apply color class only if no custom color
            rootEl.classList.add(colorClass);
            
            if (data.card_color_state && data.card_color_state !== 'normal') {
                // If no custom color but we have a color state, use default colors
                const defaultColors = {
                    'yellow': '#FFC107',
                    'orange': '#FF9800',
                    'red': '#F44336'
                };
                const defaultColor = defaultColors[data.card_color_state];
                if (defaultColor) {
                    rootEl.style.borderLeft = `4px solid ${defaultColor}`;
                    rootEl.style.backgroundColor = this.hexToRgba(defaultColor, 0.1);
                }
            } else if (!data.card_color_state) {
                // Fallback: if we have a color class but no state, try to apply default color based on class
                const classToColor = {
                    'oe_kanban_card_yellow': '#FFC107',
                    'oe_kanban_card_orange': '#FF9800',
                    'oe_kanban_card_red': '#F44336'
                };
                const fallbackColor = classToColor[colorClass];
                if (fallbackColor) {
                    rootEl.style.borderLeft = `4px solid ${fallbackColor}`;
                    rootEl.style.backgroundColor = this.hexToRgba(fallbackColor, 0.1);
                }
            }
        }
        
        //console.log(logMessage);
    },
    
    hexToRgba(hex, alpha = 1) {
        // Convert hex to rgba (supports both #RRGGBB and #RGB formats)
        if (!hex || !hex.startsWith('#')) {
            return `rgba(0, 0, 0, ${alpha})`;
        }
        
        let r, g, b;
        if (hex.length === 4) {
            // Short format #RGB
            r = parseInt(hex[1] + hex[1], 16);
            g = parseInt(hex[2] + hex[2], 16);
            b = parseInt(hex[3] + hex[3], 16);
        } else {
            // Long format #RRGGBB
            r = parseInt(hex.slice(1, 3), 16);
            g = parseInt(hex.slice(3, 5), 16);
            b = parseInt(hex.slice(5, 7), 16);
        }
        
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
});

patch(KanbanRenderer.prototype, {
    setup() {
        super.setup();
        
        onMounted(() => {
            setTimeout(() => {
                //console.log("🔄 Force refreshing kanban cards after mount");
                this.forceRefreshColors();
            }, 500);
        });
    },
    
    forceRefreshColors() {
        const cards = this.rootRef?.el?.querySelectorAll('.o_kanban_record');
        if (cards) {
            //console.log(`🔄 Forcing color refresh for ${cards.length} cards`);
        }
    }
});

//console.log("✅ CRM Kanban Color Patch Applied Successfully");