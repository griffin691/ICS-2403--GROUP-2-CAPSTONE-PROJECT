import socket
import json
import time
import random
import csv
import threading

# --- CONFIGURATION ---
EDGE_PORTS = [8001, 8002] 

# FIX: A small pool of repeat users to ensure CACHE HITS happen
REPEAT_USERS = [f"User_{i}" for i in range(1, 6)] # Only User_1 to User_5

ACTIONS = [
    # Heavy bias towards CHECK_BALANCE to demonstrate caching
    {"action": "CHECK_BALANCE"}, 
    {"action": "CHECK_BALANCE"},
    {"action": "CHECK_BALANCE"},
    {"action": "BUY_BUNDLE", "amount": 100},
    {"action": "TRANSFER", "amount": 50, "recipient": "User_B"}
]

def send_request(thread_index):
    port = random.choice(EDGE_PORTS)
    
    # FIX: Pick an existing user from our small list
    user_id = random.choice(REPEAT_USERS)
    
    txn = random.choice(ACTIONS).copy()
    txn['user_id'] = user_id
    
    if txn['action'] == "TRANSFER":
        txn['recipient'] = f"User_{random.randint(10, 20)}" # Transfer to someone else

    start_time = time.time()
    status = "ERROR"
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect(('localhost', port))
            s.sendall(json.dumps(txn).encode('utf-8'))
            resp = s.recv(4096).decode('utf-8')
            if resp: status = "SUCCESS"
            
    except: status = "FAILED"
    
    # Log latency
    end_time = time.time()
    latency = (end_time - start_time) * 1000 
    with open('latency_log.csv', 'a', newline='') as f:
        csv.writer(f).writerow([time.time(), user_id, status, latency])

def run_simulation():
    # Reset Log
    with open('latency_log.csv', 'w', newline='') as f:
        csv.writer(f).writerow(["Timestamp", "User_ID", "Status", "Latency_ms"])
        
    print("🚀 Starting Simulation with REPEAT USERS (To trigger Cache Hits)...")
    
    while True:
        threads = []
        # Launch 5 requests at once
        for i in range(5): 
            t = threading.Thread(target=send_request, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads: t.join()
        time.sleep(1) # Slower pace so you can read the logs

if __name__ == "__main__":
    run_simulation()