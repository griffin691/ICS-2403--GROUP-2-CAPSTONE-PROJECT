import socket
import json
import time
import csv
import os

# Connect to one of your Edge Nodes
EDGE_PORT = 8001 

# --- HELPER: LOG FOR DASHBOARD ---
def log_latency(user_id, status, latency_ms):
    """Writes to the same file the Traffic Generator uses, so the Dashboard sees it."""
    file_exists = os.path.exists('latency_log.csv')
    try:
        with open('latency_log.csv', 'a', newline='') as f:
            writer = csv.writer(f)
            # If we accidentally deleted the file, recreate headers
            if not file_exists:
                writer.writerow(["Timestamp", "User_ID", "Status", "Latency_ms"])
            
            writer.writerow([time.time(), user_id, status, latency_ms])
    except Exception as e:
        print(f"⚠️ Could not write to dashboard log: {e}")

def send_command(request):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect(('localhost', EDGE_PORT))
            s.sendall(json.dumps(request).encode('utf-8'))
            resp = s.recv(4096).decode('utf-8')
            return json.loads(resp)
    except Exception as e:
        return {"status": "ERROR", "msg": str(e)}

def main():
    print("--- 🎮 TELCOGRID MANUAL CONTROL ---")
    print("   Demonstrate: Balance Checks, Transfers, and Bundles")
    
    while True:
        print("\n" + "="*40)
        print("1️⃣  Check Balance")
        print("2️⃣  Transfer Airtime")
        print("3️⃣  Buy Bundle")
        print("0️⃣  Exit")
        
        choice = input("👉 Select Action: ")
        
        if choice == "0": break
        
        # 1. Who is acting?
        user_num = input("👤 Select User ID (1-5): ")
        user_id = f"User_{user_num}"
        
        req = {}

        # 2. Build the Request
        if choice == "1":
            req = {"action": "CHECK_BALANCE", "user_id": user_id}
            
        elif choice == "2":
            recipient_num = input("   To whom? (User ID 1-5): ")
            amount = int(input("   Amount to transfer: "))
            req = {
                "action": "TRANSFER", 
                "user_id": user_id, 
                "recipient": f"User_{recipient_num}", 
                "amount": amount
            }
            
        elif choice == "3":
            amount = int(input("   Cost of Bundle (e.g. 100): "))
            req = {
                "action": "BUY_BUNDLE", 
                "user_id": user_id, 
                "amount": amount
            }

        # 3. Send and Show Result
        print(f"\n📡 Sending {req['action']} for {user_id}...")
        start = time.time()
        
        resp = send_command(req)
        
        end = time.time()
        lat = (end - start) * 1000
        
        # 4. LOG IT FOR THE DASHBOARD (The Fix)
        status = resp.get("status", "ERROR")
        log_latency(user_id, status, lat)
        
        # 5. Show Output
        print(f"✅ RESPONSE: {resp.get('msg')}")
        if 'new_balance' in resp:
            print(f"💰 New Balance: {resp['new_balance']} KES")
        print(f"⏱️  Latency: {lat:.2f}ms")

if __name__ == "__main__":
    main()