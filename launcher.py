import subprocess
import time
import sys
import platform

def launch_system():
    print("🚀 Initializing TelcoGrid Distributed System...")

    # The list of components to start
    # Format: ("Window Title", "Command to Run")
    components = [
        ("CLOUD NODE", "python nodes.py cloud"),
        ("CORE A", "python nodes.py core_a"),
        ("CORE B", "python nodes.py core_b"),
        ("EDGE 1", "python nodes.py edge_1"),
        ("EDGE 2", "python nodes.py edge_2"),
        ("DASHBOARD", "python -m streamlit run dashboard.py")
    ]

    for title, command in components:
        print(f"   ...Starting {title}")
        
        # This command is specific to Windows:
        # 'start' = Open new window
        # 'cmd /k' = Keep the window open even if the script crashes (good for debugging)
        full_command = f'start "{title}" cmd /k {command}'
        
        try:
            subprocess.Popen(full_command, shell=True)
            time.sleep(1) # Wait 1s between starts to prevent port conflicts
        except Exception as e:
            print(f"❌ Failed to start {title}: {e}")

    print("\n✅ System Online!")
    print("👉 Run 'python traffic_generator.py' in this terminal when ready to simulate traffic.")

if __name__ == "__main__":
    if platform.system() != "Windows":
        print("❌ This script is designed for Windows (cmd.exe).")
    else:
        launch_system()