document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const healthZone = document.getElementById('led-health-zone');
    const manaZone = document.getElementById('led-mana-zone');
    
    const dotaStateVal = document.getElementById('dota-state');
    const dotaLight = document.getElementById('dota-light');
    
    const wledStateVal = document.getElementById('wled-state');
    const wledLight = document.getElementById('wled-light');
    
    const heroNameVal = document.getElementById('hero-name');
    
    const healthValText = document.getElementById('health-value-text');
    const healthProgress = document.getElementById('health-progress');
    
    const manaValText = document.getElementById('mana-value-text');
    const manaProgress = document.getElementById('mana-progress');
    
    const testModeToggle = document.getElementById('test-mode-toggle');
    const testSlidersBox = document.getElementById('test-sliders-box');
    const testHealthSlider = document.getElementById('test-health-slider');
    const testManaSlider = document.getElementById('test-mana-slider');
    const testHealthLbl = document.getElementById('test-health-lbl');
    const testManaLbl = document.getElementById('test-mana-lbl');
    
    const configForm = document.getElementById('config-form');
    const saveBtn = document.getElementById('save-config-btn');
    
    // Virtual LEDs array
    const healthLEDs = [];
    const manaLEDs = [];
    
    // Configurations
    let healthCount = 150;
    let manaCount = 150;
    let isTestMode = false;
    
    // Generate mini LEDs dynamically
    function generateVirtualLEDs(hCount, mCount) {
        healthZone.innerHTML = '';
        manaZone.innerHTML = '';
        healthLEDs.length = 0;
        manaLEDs.length = 0;
        
        for (let i = 0; i < hCount; i++) {
            const led = document.createElement('div');
            led.classList.add('mini-led');
            healthZone.appendChild(led);
            healthLEDs.push(led);
        }
        
        for (let i = 0; i < mCount; i++) {
            const led = document.createElement('div');
            led.classList.add('mini-led');
            manaZone.appendChild(led);
            manaLEDs.push(led);
        }
    }
    
    // Initial generation
    generateVirtualLEDs(healthCount, manaCount);
    
    // Fetch initial configuration from the server
    async function loadConfig() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            
            if (data.config) {
                const cfg = data.config;
                
                // Set form fields
                document.getElementById('wled-ip').value = cfg.wled_ip || '';
                document.getElementById('wled-port').value = cfg.wled_port || 21324;
                document.getElementById('layout-direction').value = cfg.direction || 'left_to_right';
                
                healthCount = cfg.health_count || 150;
                manaCount = cfg.mana_count || 150;
                document.getElementById('health-leds').value = healthCount;
                document.getElementById('mana-leds').value = manaCount;
                
                document.getElementById('color-health-active').value = cfg.health_color || '#00ff66';
                document.getElementById('color-health-bg').value = cfg.health_bg || '#150505';
                
                document.getElementById('color-mana-active').value = cfg.mana_color || '#0066ff';
                document.getElementById('color-mana-bg').value = cfg.mana_bg || '#050515';
                
                document.getElementById('reverse-strip').checked = cfg.reverse_strip !== false;
                
                // Regenerate if counts changed
                generateVirtualLEDs(healthCount, manaCount);
            }
        } catch (err) {
            console.error('Error loading config:', err);
        }
    }
    
    loadConfig();
    
    // Form config submit
    configForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const originalBtnText = saveBtn.querySelector('.btn-text').innerText;
        saveBtn.querySelector('.btn-text').innerText = 'SAVING...';
        saveBtn.disabled = true;
        
        const formData = new FormData(configForm);
        const configData = {};
        formData.forEach((value, key) => {
            if (key === 'wled_port' || key === 'health_count' || key === 'mana_count') {
                configData[key] = parseInt(value, 10);
            } else if (key === 'reverse_strip') {
                configData[key] = true;
            } else {
                configData[key] = value;
            }
        });
        
        if (!configData.reverse_strip) {
            configData.reverse_strip = false;
        }
        
        try {
            const res = await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(configData)
            });
            const result = await res.json();
            
            if (result.success) {
                showNotification('SYSTEM CONFIGURATION UPDATED');
                
                // Update local bounds
                healthCount = configData.health_count;
                manaCount = configData.mana_count;
                generateVirtualLEDs(healthCount, manaCount);
            } else {
                showNotification('ERROR SAVING CONFIGURATION', true);
            }
        } catch (err) {
            showNotification('NETWORK FAILURE', true);
            console.error(err);
        } finally {
            saveBtn.querySelector('.btn-text').innerText = originalBtnText;
            saveBtn.disabled = false;
        }
    });
    
    // Toggle manual testing mode
    testModeToggle.addEventListener('change', (e) => {
        isTestMode = e.target.checked;
        if (isTestMode) {
            testSlidersBox.classList.remove('disabled');
            testHealthSlider.disabled = false;
            testManaSlider.disabled = false;
            sendTestData();
        } else {
            testSlidersBox.classList.add('disabled');
            testHealthSlider.disabled = true;
            testManaSlider.disabled = true;
            fetch('/api/test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: false })
            });
        }
    });
    
    function sendTestData() {
        if (!isTestMode) return;
        const hp = parseInt(testHealthSlider.value, 10);
        const mp = parseInt(testManaSlider.value, 10);
        
        testHealthLbl.innerText = `${hp}%`;
        testManaLbl.innerText = `${mp}%`;
        
        fetch('/api/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                enabled: true,
                health_percent: hp,
                mana_percent: mp
            })
        }).catch(err => console.error('Error sending manual test packet:', err));
    }
    
    testHealthSlider.addEventListener('input', sendTestData);
    testManaSlider.addEventListener('input', sendTestData);
    
    // Notification Toast System
    function showNotification(msg, isError = false) {
        const toast = document.createElement('div');
        toast.style.position = 'fixed';
        toast.style.bottom = '30px';
        toast.style.right = '30px';
        toast.style.background = isError ? 'rgba(255, 0, 51, 0.9)' : 'rgba(0, 255, 102, 0.9)';
        toast.style.border = isError ? '1px solid #ff0033' : '1px solid #00ff66';
        toast.style.color = '#fff';
        toast.style.padding = '12px 24px';
        toast.style.fontFamily = 'Orbitron, sans-serif';
        toast.style.fontSize = '12px';
        toast.style.letterSpacing = '1px';
        toast.style.borderRadius = '4px';
        toast.style.boxShadow = isError ? '0 0 15px rgba(255, 0, 51, 0.4)' : '0 0 15px rgba(0, 255, 102, 0.4)';
        toast.style.zIndex = '9999';
        toast.innerText = msg;
        
        document.body.appendChild(toast);
        setTimeout(() => {
            toast.style.transition = 'opacity 0.5s ease';
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 500);
        }, 3000);
    }
    
    // Status polling loop
    async function pollStatus() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            
            // 1. Dota Status update
            if (data.dota_connected) {
                dotaStateVal.innerText = 'ONLINE';
                dotaStateVal.style.color = 'var(--health-color)';
                dotaLight.className = 'status-light green';
            } else {
                dotaStateVal.innerText = 'DISCONNECTED';
                dotaStateVal.style.color = 'var(--text-secondary)';
                dotaLight.className = 'status-light red';
            }
            
            // 2. WLED Status update
            if (data.wled_connected) {
                wledStateVal.innerText = `ONLINE (${data.config.wled_ip})`;
                wledStateVal.style.color = 'var(--health-color)';
                wledLight.className = 'status-light green';
            } else {
                wledStateVal.innerText = `OFFLINE (${data.config.wled_ip})`;
                wledStateVal.style.color = 'var(--red-alert)';
                wledLight.className = 'status-light red';
            }
            
            // 3. Hero Name update
            if (data.game_state && data.game_state.hero) {
                const name = data.game_state.hero.name || 'NO HERO';
                const cleanName = name.replace('npc_dota_hero_', '').replace(/_/g, ' ').toUpperCase();
                heroNameVal.innerText = cleanName;
                
                const hp = data.game_state.hero.health || 0;
                const maxHp = data.game_state.hero.max_health || 0;
                const hpPct = data.game_state.hero.health_percent || 0;
                
                healthValText.innerText = `${hp} / ${maxHp} (${hpPct}%)`;
                healthProgress.style.width = `${hpPct}%`;
                
                const mp = data.game_state.hero.mana || 0;
                const maxMp = data.game_state.hero.max_mana || 0;
                const mpPct = data.game_state.hero.mana_percent || 0;
                
                manaValText.innerText = `${Math.floor(mp)} / ${maxMp} (${mpPct}%)`;
                manaProgress.style.width = `${mpPct}%`;
            } else {
                heroNameVal.innerText = 'NO HERO DETECTED';
                healthValText.innerText = '0 / 0 (0%)';
                healthProgress.style.width = '0%';
                manaValText.innerText = '0 / 0 (0%)';
                manaProgress.style.width = '0%';
            }
            
            // 4. Update the Virtual LED Preview bar
            if (data.led_colors && data.led_colors.length > 0) {
                const colors = data.led_colors;
                
                for (let i = 0; i < healthCount; i++) {
                    const r = colors[i * 3];
                    const g = colors[i * 3 + 1];
                    const b = colors[i * 3 + 2];
                    
                    if (healthLEDs[i]) {
                        healthLEDs[i].style.backgroundColor = `rgb(${r}, ${g}, ${b})`;
                        if (r > 30 || g > 30 || b > 30) {
                            healthLEDs[i].style.boxShadow = `0 0 6px rgba(${r}, ${g}, ${b}, 0.6)`;
                        } else {
                            healthLEDs[i].style.boxShadow = 'none';
                        }
                    }
                }
                
                const manaOffset = healthCount;
                for (let i = 0; i < manaCount; i++) {
                    const r = colors[(manaOffset + i) * 3];
                    const g = colors[(manaOffset + i) * 3 + 1];
                    const b = colors[(manaOffset + i) * 3 + 2];
                    
                    if (manaLEDs[i]) {
                        manaLEDs[i].style.backgroundColor = `rgb(${r}, ${g}, ${b})`;
                        if (r > 30 || g > 30 || b > 30) {
                            manaLEDs[i].style.boxShadow = `0 0 6px rgba(${r}, ${g}, ${b}, 0.6)`;
                        } else {
                            manaLEDs[i].style.boxShadow = 'none';
                        }
                    }
                }
            }
            
        } catch (err) {
            console.error('Polling error:', err);
        }
    }
    
    setInterval(pollStatus, 250);
});
