import socket
import threading
import json
import time
import sys
import psutil
import csv
import os
import random
import datetime

# --- CONFIGURATION ---
def load_config():
    if not os.path.exists('config.json'): return {}
    with open('config.json', 'r') as f: return json.load(f)

CONFIG = load_config()

# --- HELPER 1: SHARED ACCOUNTS DB ---
ACCOUNTS_FILE = "accounts.json"

def init_accounts():
    if not os.path.exists(ACCOUNTS_FILE):
        data = {f"User_{i}": 1000 for i in range(1, 6)}
        with open(ACCOUNTS_FILE, 'w') as f: json.dump(data, f)

def get_balance(user_id):
    try:
        with open(ACCOUNTS_FILE, 'r') as f: return json.load(f).get(user_id, 0)
    except: return 0

def update_balance(user_id, new_amount):
    try:
        with open(ACCOUNTS_FILE, 'r') as f: data = json.load(f)
        data[user_id] = new_amount
        with open(ACCOUNTS_FILE, 'w') as f: json.dump(data, f)
        return True
    except: return False

# --- HELPER 2: LOGGING (Private Files) ---
def print_log(node_name, event_type, details, color_code="37"):
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"\033[{color_code}m[{timestamp}] [{node_name}] {event_type.ljust(15)} | {details}\033[0m")
    
    # Save to node-specific log file
    filename = f"logs_{node_name}.csv"
    try:
        if not os.path.exists(filename):
            with open(filename, 'w', newline='') as f:
                csv.writer(f).writerow(["Timestamp", "Node", "Event", "Details"])
        with open(filename, 'a', newline='') as f:
            csv.writer(f).writerow([timestamp, node_name, event_type, details])
    except: pass

# --- HELPER 3: NEW CORE USAGE TRACKER (For Pie Chart) ---
def log_core_task(core_name, action):
    """Writes to a shared CSV specifically for the Pie Chart"""
    try:
        file_exists = os.path.exists('core_usage.csv')
        with open('core_usage.csv', 'a', newline='') as f:
            writer = csv.writer(f)
            if not file_exists: 
                writer.writerow(["Timestamp", "Core", "Action"]) # Header
            writer.writerow([time.time(), core_name, action])
    except: pass

# --- GENERIC NODE ---
class GenericNode:
    def __init__(self, name, port, role):
        self.name = name
        self.port = port
        self.role = role
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('localhost', port))
        self.sock.listen(5)
        if self.role == "core": init_accounts()
        print_log(self.name, "SYSTEM START", f"Online on Port {self.port}", "32")
        threading.Thread(target=self.monitor_resources, daemon=True).start()

    def start(self):
        while self.running:
            try:
                client, addr = self.sock.accept()
                threading.Thread(target=self.handle_connection, args=(client,)).start()
            except: break

    def send_json(self, ip, port, data):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((ip, port))
                s.sendall(json.dumps(data).encode('utf-8'))
                return json.loads(s.recv(4096).decode('utf-8'))
        except: return {"status": "ERROR", "msg": "Node Unreachable"}

    def monitor_resources(self):
        pid = os.getpid()
        py = psutil.Process(pid)
        while self.running:
            try:
                cpu = py.cpu_percent(interval=1)
                mem = py.memory_info().rss / 1024 / 1024
                with open('system_metrics.csv', 'a', newline='') as f:
                    csv.writer(f).writerow([time.time(), self.name, self.role, cpu, mem])
            except: pass
            time.sleep(2)

    def handle_connection(self, client): pass

# --- EDGE NODE (With Failover) ---
class EdgeNode(GenericNode):
    def __init__(self, name, port, role):
        super().__init__(name, port, role)
        self.cache = {} 

    def handle_connection(self, client):
        try:
            data = json.loads(client.recv(1024).decode('utf-8'))
            user = data.get('user_id', 'Unknown')
            action = data.get('action', 'Unknown')
            response = {"status": "ERROR", "msg": "Cores Unreachable"}

            print_log(self.name, "📨 REQUEST RX", f"User: {user} | Action: {action}", "36")

            if action == "CHECK_BALANCE":
                if user in self.cache:
                    print_log(self.name, "⚡ CACHE HIT", f"Bal: {self.cache[user]}", "32")
                    response = {"status": "SUCCESS", "msg": f"Cached: {self.cache[user]}", "new_balance": self.cache[user]}
                else:
                    print_log(self.name, "⚠️ CACHE MISS", "Forwarding...", "33")
                    random.shuffle(CONFIG['core_nodes'])
                    for core in CONFIG['core_nodes']:
                        response = self.send_json(core['ip'], core['port'], data)
                        if response['status'] != "ERROR":
                            if response.get('status') == "SUCCESS": self.cache[user] = response.get('new_balance')
                            break
            else:
                random.shuffle(CONFIG['core_nodes'])
                for core in CONFIG['core_nodes']:
                    print_log(self.name, "➡️ FORWARDING", f"To {core['name']}", "33")
                    response = self.send_json(core['ip'], core['port'], data)
                    if response['status'] != "ERROR":
                        if response.get('status') == "SUCCESS": self.cache[user] = response.get('new_balance')
                        break
                    print_log(self.name, "⚠️ FAILOVER", f"{core['name']} Down!", "31")

            client.sendall(json.dumps(response).encode('utf-8'))
        except Exception as e: print_log(self.name, "❌ ERROR", str(e), "31")
        finally: client.close()

# --- CORE NODE (Logs Tasks for Pie Chart) ---
class CoreNode(GenericNode):
    def handle_connection(self, client):
        try:
            data = json.loads(client.recv(1024).decode('utf-8'))
            user = data.get('user_id')
            action = data.get('action')

            print_log(self.name, "📥 RECEIVED", f"Action: {action}", "35")
            time.sleep(0.5)
            
            response = {"status": "ERROR", "msg": "Unknown"}
            current_bal = get_balance(user)
            
            success = False # Track if we should log to pie chart

            if action == "BUY_BUNDLE":
                amount = data.get('amount', 0)
                if current_bal >= amount:
                    update_balance(user, current_bal - amount)
                    print_log(self.name, "⚙️ PROCESSED", f"Bundle {amount}", "35")
                    response = {"status": "SUCCESS", "msg": "Bundle OK", "new_balance": current_bal - amount}
                    success = True
                else: response = {"status": "FAILED", "msg": "Low Funds"}

            elif action == "TRANSFER":
                recipient = data.get('recipient')
                amount = data.get('amount', 0)
                recip_bal = get_balance(recipient)
                if current_bal >= amount:
                    update_balance(user, current_bal - amount)
                    update_balance(recipient, recip_bal + amount)
                    print_log(self.name, "⚙️ PROCESSED", f"Transfer {amount}", "35")
                    response = {"status": "SUCCESS", "msg": "Transfer OK", "new_balance": current_bal - amount}
                    success = True
                else: response = {"status": "FAILED", "msg": "Failed"}

            elif action == "CHECK_BALANCE":
                print_log(self.name, "🔍 QUERY DB", "Read Balance", "35")
                response = {"status": "SUCCESS", "msg": "Balance OK", "new_balance": current_bal}
                # We usually don't log 'Reads' for load balancing charts, but you can if you want.
                # success = True # Uncomment to count Balance Checks in the Pie Chart

            if success:
                # --- THIS LINE SAVES DATA FOR THE PIE CHART ---
                log_core_task(self.name, action)

                cloud = CONFIG['cloud']
                data['final_balance'] = response.get('new_balance')
                print_log(self.name, "☁️ SYNCING", "To Cloud...", "35")
                self.send_json(cloud['ip'], cloud['port'], data)
            
            client.sendall(json.dumps(response).encode('utf-8'))
        except Exception as e: print_log(self.name, "❌ ERROR", str(e), "31")
        finally: client.close()

# --- CLOUD NODE ---
class CloudNode(GenericNode):
    def handle_connection(self, client):
        try:
            data = json.loads(client.recv(1024).decode('utf-8'))
            if data.get('action'):
                with open('cloud_db.txt', 'a') as f: f.write(f"{time.time()} | {data}\n")
                print_log(self.name, "💾 SAVED", "Committed", "32")
            client.sendall(json.dumps({"status": "COMMITTED"}).encode('utf-8'))
        except: pass
        finally: client.close()

# --- MAIN ---
if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit()
    # Init Tracking File for Pie Chart
    if not os.path.exists('core_usage.csv'):
        with open('core_usage.csv', 'w', newline='') as f:
            csv.writer(f).writerow(["Timestamp", "Core", "Action"])
            
    # Init Metrics
    if not os.path.exists('system_metrics.csv'):
        with open('system_metrics.csv', 'w', newline='') as f:
            csv.writer(f).writerow(["Timestamp", "Node", "Role", "CPU", "RAM"])

    role_map = {
        "cloud": ("Cloud_Main", 6000, "cloud"),
        "core_a": ("Core_A", 5001, "core"),
        "core_b": ("Core_B", 5002, "core"),
        "edge_1": ("Edge_Juja", 8001, "edge"),
        "edge_2": ("Edge_Westlands", 8002, "edge")
    }
    
    key = sys.argv[1]
    if key in role_map:
        name, port, role = role_map[key]
        if role == "edge": EdgeNode(name, port, role).start()
        elif role == "core": CoreNode(name, port, role).start()
        elif role == "cloud": CloudNode(name, port, role).start()