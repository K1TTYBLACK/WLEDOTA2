#!/usr/bin/env python3
import os
import sys
import json
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Defaults
PORT = 53000
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
DEFAULT_CONFIG = {
    "wled_ip": "192.168.8.197",
    "wled_port": 21324,
    "direction": "inside_out",
    "health_count": 150,
    "mana_count": 150,
    "health_color": "#00ff66",
    "health_bg": "#150505",
    "mana_color": "#0066ff",
    "mana_bg": "#050515",
    "reverse_strip": True,
    "brightness": 100
}

# Global state
config = DEFAULT_CONFIG.copy()
game_state = {}
dota_connected = False
wled_connected = False
last_gsi_time = 0.0

test_mode_enabled = False
test_health_percent = 100
test_mana_percent = 100

latest_led_colors = []  # For the web preview

# Lock for thread-safe state sharing
state_lock = threading.Lock()


def load_config():
    global config
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                loaded = json.load(f)
                config.update(loaded)
                print(f"[CONFIG] Loaded settings from {CONFIG_FILE}")
        except Exception as e:
            print(f"[CONFIG] Error loading settings: {e}. Using defaults.")
    else:
        save_config()


def save_config():
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=4)
            print(f"[CONFIG] Settings saved to {CONFIG_FILE}")
    except Exception as e:
        print(f"[CONFIG] Error saving settings: {e}")


def install_gsi_config():
    """Finds Steam installation and automatically installs the GSI cfg."""
    dota_paths = [
        os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta"),
        os.path.expanduser("~/.steam/steam/steamapps/common/dota 2 beta"),
        os.path.expanduser("~/.steam/root/steamapps/common/dota 2 beta")
    ]
    
    cfg_filename = "gamestate_integration_wled.cfg"
    source_cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), cfg_filename)
    
    if not os.path.exists(source_cfg):
        # Create a temporary one if template is missing
        try:
            with open(source_cfg, "w") as f:
                f.write('''"WLED Dota 2 Integration"
{
    "uri"           "http://127.0.0.1:53000/gsi"
    "timeout"       "5.0"
    "buffer"        "0.05"
    "throttle"      "0.05"
    "heartbeat"     "15.0"
    "data"
    {
        "provider"      "1"
        "player"        "1"
        "hero"          "1"
    }
}
''')
        except Exception:
            pass

    installed = False
    for base in dota_paths:
        if os.path.exists(base):
            target_dir = os.path.join(base, "game", "dota", "cfg", "gamestate_integration")
            try:
                os.makedirs(target_dir, exist_ok=True)
                target_path = os.path.join(target_dir, cfg_filename)
                with open(source_cfg, "r") as src, open(target_path, "w") as dst:
                    dst.write(src.read())
                print(f"[GSI INSTALLER] Success! GSI configuration auto-installed to: {target_path}")
                installed = True
                break
            except Exception as e:
                print(f"[GSI INSTALLER] Failed to write in {target_dir}: {e}")
                
    if not installed:
        print("[GSI INSTALLER] Could not auto-locate Steam Dota 2 folder. Please manual-copy gamestate_integration_wled.cfg to your dota/cfg/gamestate_integration/ folder.")


# Helper color math functions
def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip('#')
    if len(hex_str) == 3:
        hex_str = "".join([c*2 for c in hex_str])
    return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))


# WLED Network Thread (HTTP Check)
def wled_ping_worker():
    global wled_connected
    while True:
        with state_lock:
            wled_ip = config["wled_ip"]
            
        try:
            url = f"http://{wled_ip}/json/state"
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as response:
                status = response.status == 200
        except Exception:
            status = False
            
        with state_lock:
            wled_connected = status
            
        time.sleep(5.0)


# WLED UDP Real-time controller thread (10Hz loop)
def wled_udp_worker():
    global latest_led_colors, dota_connected
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    while True:
        loop_start = time.time()
        
        with state_lock:
            wled_ip = config["wled_ip"]
            wled_port = config["wled_port"]
            h_count = config["health_count"]
            m_count = config["mana_count"]
            direction = config["direction"]
            reverse_layout = config.get("reverse_strip", True)
            brightness = max(0, min(100, config.get("brightness", 100))) / 100.0
            
            # Read state
            curr_gsi_time = last_gsi_time
            now = time.time()
            
            # Check connection timeout (10 seconds without GSI)
            dota_connected = (now - curr_gsi_time < 10.0)
            
            # Select values depending on mode
            if test_mode_enabled:
                hp_pct = test_health_percent
                mp_pct = test_mana_percent
                hero_alive = True
                active_mode = True
            elif dota_connected:
                hero = game_state.get("hero", {})
                hp_pct = hero.get("health_percent", 0)
                mp_pct = hero.get("mana_percent", 0)
                hero_alive = hero.get("alive", True)
                active_mode = True
            else:
                active_mode = False
                
        # 1. COMPUTE LED COLORS
        total_leds = h_count + m_count
        colors = [(0, 0, 0)] * total_leds
        
        if active_mode:
            # Active Health/Mana bars
            h_col = hex_to_rgb(config["health_color"])
            h_bg = hex_to_rgb(config["health_bg"])
            
            m_col = hex_to_rgb(config["mana_color"])
            m_bg = hex_to_rgb(config["mana_bg"])
            
            if not hero_alive:
                hp_pct = 0
                
            # Compute number of active LEDs
            active_h_leds = int((hp_pct / 100.0) * h_count + 0.5) if hero_alive else 0
            active_m_leds = int((mp_pct / 100.0) * m_count + 0.5)
            
            # Map Health segment (0 to h_count - 1)
            for i in range(h_count):
                is_active = (i < active_h_leds)
                col = h_col if is_active else h_bg
                
                # Layout mapping
                if direction == "left_to_right" or direction == "outside_in":
                    colors[i] = col
                elif direction == "right_to_left" or direction == "inside_out":
                    colors[h_count - 1 - i] = col
                    
            # Map Mana segment (h_count to h_count + m_count - 1)
            for i in range(m_count):
                is_active = (i < active_m_leds)
                col = m_col if is_active else m_bg
                
                # Layout mapping
                if direction == "left_to_right" or direction == "inside_out":
                    colors[h_count + i] = col
                elif direction == "right_to_left" or direction == "outside_in":
                    colors[h_count + m_count - 1 - i] = col
        else:
            # IDLE SOLID PATTERN
            h_col_dim = hex_to_rgb(config["health_color"])
            m_col_dim = hex_to_rgb(config["mana_color"])
            
            h_idle = (int(h_col_dim[0] * 0.15), int(h_col_dim[1] * 0.15), int(h_col_dim[2] * 0.15))
            m_idle = (int(m_col_dim[0] * 0.15), int(m_col_dim[1] * 0.15), int(m_col_dim[2] * 0.15))
            
            for i in range(h_count):
                colors[i] = h_idle
            for i in range(m_count):
                colors[h_count + i] = m_idle
                
        # Apply global brightness
        colors = [
            (int(r * brightness), int(g * brightness), int(b * brightness))
            for (r, g, b) in colors
        ]

        # Handle Entire Strip Reversal
        if reverse_layout:
            colors.reverse()
            
        latest_led_colors = [c for led in colors for c in led]
        
        # 2. COMPILE DRGB PACKET
        packet = bytearray(2 + len(colors) * 3)
        packet[0] = 2
        packet[1] = 2
        
        for idx, (r, g, b) in enumerate(colors):
            offset = 2 + idx * 3
            packet[offset] = max(0, min(255, r))
            packet[offset+1] = max(0, min(255, g))
            packet[offset+2] = max(0, min(255, b))
            
        # 3. TRANSMIT UDP
        try:
            sock.sendto(packet, (wled_ip, wled_port))
        except Exception:
            pass
            
        # Maintain 10Hz frequency
        elapsed = time.time() - loop_start
        sleep_time = max(0.01, 0.10 - elapsed)
        time.sleep(sleep_time)


# Custom Web Handler
class DashboardHTTPHandler(BaseHTTPRequestHandler):
    
    def log_message(self, format, *args):
        pass
        
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        global config, dota_connected, wled_connected, game_state, latest_led_colors
        
        if self.path == "/api/status":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            
            with state_lock:
                status_payload = {
                    "dota_connected": dota_connected,
                    "wled_connected": wled_connected,
                    "game_state": game_state,
                    "led_colors": latest_led_colors,
                    "config": config
                }
            self.wfile.write(json.dumps(status_payload).encode("utf-8"))
            return
            
        clean_path = self.path.split('?')[0]
        if clean_path == "/":
            clean_path = "/index.html"
            
        web_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
        file_path = os.path.abspath(os.path.join(web_root, clean_path.lstrip("/")))
        
        if not file_path.startswith(web_root) or not os.path.exists(file_path) or os.path.isdir(file_path):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")
            return
            
        content_type = "text/plain"
        if file_path.endswith(".html"):
            content_type = "text/html"
        elif file_path.endswith(".css"):
            content_type = "text/css"
        elif file_path.endswith(".js"):
            content_type = "application/javascript"
        elif file_path.endswith(".png"):
            content_type = "image/png"
            
        self.send_response(200)
        self.send_header("Content-type", content_type)
        self.end_headers()
        
        with open(file_path, "rb") as f:
            self.wfile.write(f.read())

    def do_POST(self):
        global config, last_gsi_time, game_state, test_mode_enabled, test_health_percent, test_mana_percent
        
        if self.path == "/gsi":
            content_length = int(self.headers["Content-Length"])
            post_data = self.rfile.read(content_length).decode("utf-8")
            
            try:
                payload = json.loads(post_data)
                if "hero" in payload:
                    with state_lock:
                        game_state = payload
                        last_gsi_time = time.time()
            except Exception as e:
                print(f"[GSI] Error parsing payload: {e}")
                
            self.send_response(200)
            self.end_headers()
            return

        if self.path == "/api/config":
            content_length = int(self.headers["Content-Length"])
            post_data = self.rfile.read(content_length).decode("utf-8")
            
            try:
                new_cfg = json.loads(post_data)
                with state_lock:
                    config.update(new_cfg)
                    save_config()
                
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": True}).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
            return

        if self.path == "/api/test":
            content_length = int(self.headers["Content-Length"])
            post_data = self.rfile.read(content_length).decode("utf-8")
            
            try:
                test_data = json.loads(post_data)
                with state_lock:
                    test_mode_enabled = test_data.get("enabled", False)
                    if test_mode_enabled:
                        test_health_percent = test_data.get("health_percent", 100)
                        test_mana_percent = test_data.get("mana_percent", 100)
                        
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": True}).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()


def run_http_server():
    server_address = ("", PORT)
    httpd = ThreadingHTTPServer(server_address, DashboardHTTPHandler)
    print(f"[SERVER] Starting HTTP service on port {PORT}")
    print(f"[SERVER] Open Dashboard at: http://localhost:{PORT}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    print("[SERVER] HTTP service stopped.")


if __name__ == "__main__":
    load_config()
    install_gsi_config()
    
    ping_thread = threading.Thread(target=wled_ping_worker, daemon=True)
    ping_thread.start()
    
    udp_thread = threading.Thread(target=wled_udp_worker, daemon=True)
    udp_thread.start()
    
    run_http_server()
