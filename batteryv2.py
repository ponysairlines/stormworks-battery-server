from flask import Flask
import psutil #reads the battery percentage and the network interface (NIC) info.
import socket #makes server able to automatically get host ip_address and provide clients the battery_percentage data.
import argparse #sets arguments upon running the script
import subprocess #asks Windows for the real NIC names and Wi-Fi details
import platform
import sys
parser = argparse.ArgumentParser()
parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
parser.add_argument("--port", "-p", type=int, default=8888, help="custom port number for the server (default: 8888)")
parser.add_argument("--nic", "-n", type=str, default=None, help="Specify the network interface card (NIC) to obtain the IP address from (default: None)")
args = parser.parse_args()
portnum = args.port #default port number
DUPLEX_NAMES = {psutil.NIC_DUPLEX_FULL: "full", psutil.NIC_DUPLEX_HALF: "half", psutil.NIC_DUPLEX_UNKNOWN: "unknown"}

def get_active_nics():
    #only NICs that are up AND have a real IPv4 address (= an active connection). Loopback and 169.254.x.x (no DHCP) are skipped.
    all_nic_stats = psutil.net_if_stats()
    active_nics = {}
    for nic_name, nic_addrs in psutil.net_if_addrs().items():
        nic_stats = all_nic_stats.get(nic_name)
        if nic_stats is None or not nic_stats.isup:
            continue
        ipv4_addr, mac_addr = None, ""
        for addr in nic_addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith(("127.", "169.254.")):
                ipv4_addr = addr.address
            elif addr.family == psutil.AF_LINK:
                mac_addr = addr.address
        if ipv4_addr:
            active_nics[nic_name] = {"ip": ipv4_addr, "mac": mac_addr, "speed": nic_stats.speed, "duplex": nic_stats.duplex}
    return active_nics

def is_wifi(nic_name):
    return any(keyword in nic_name.lower() for keyword in ("wi-fi", "wifi", "wlan", "wireless"))

def pick_default_nic(nics):
    #Ethernet before Wi-Fi, then highest bandwidth, then highest MAC-address.
    return max(nics, key=lambda nic_name: (not is_wifi(nic_name), nics[nic_name]["speed"], nics[nic_name]["mac"]))

def get_windows_adapter_info():
    #real adapter name (e.g. "Intel(R) Wi-Fi 6 AX201") and current link speed, keyed by the short NIC name.
    adapter_info = {}
    if platform.system() != "Windows":
        return adapter_info
    try:
        output = subprocess.run(["powershell", "-NoProfile", "-Command",
                                 "Get-NetAdapter | ForEach-Object { $_.Name + '|' + $_.InterfaceDescription + '|' + $_.LinkSpeed }"],
                                capture_output=True, text=True, errors="replace", timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return adapter_info
    for line in output.splitlines():
        fields = line.split("|")
        if len(fields) == 3:
            adapter_info[fields[0].strip()] = {"desc": fields[1].strip(), "linkspeed": fields[2].strip()}
    return adapter_info

def get_wifi_details():
    #everything "netsh wlan show interfaces" reports (radio type, band, channel, rx/tx rate...), keyed by NIC name.
    #the first "key : value" line of each block is the NIC name, so this also works on a non-English Windows.
    wifi_details = {}
    if platform.system() != "Windows":
        return wifi_details
    try:
        output = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, errors="replace", timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return wifi_details
    current_nic = None
    for line in output.splitlines():
        if not line.strip():
            current_nic = None
            continue
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if not value:
            continue
        if current_nic is None:
            current_nic = value
            wifi_details[current_nic] = {}
        else:
            wifi_details[current_nic][key] = value
    return wifi_details

def select_nic():
    global ipaddr
    adapter_info = get_windows_adapter_info()
    wifi_details = get_wifi_details() if args.verbose else {}
    nic_names = list(nics)
    for index, nic_name in enumerate(nic_names, start=1):
        nic = nics[nic_name]
        adapter = adapter_info.get(nic_name, {})
        link_speed = adapter.get("linkspeed") or (f"{nic['speed']} Mbps" if nic["speed"] else "unknown speed")
        print(f"[{index}]. {nic_name} - {adapter.get('desc', 'unknown adapter')} - {nic['ip']} - {link_speed}")
        if args.verbose:
            print(f"     Duplex: {DUPLEX_NAMES.get(nic['duplex'], 'unknown')}")
            for key, value in wifi_details.get(nic_name, {}).items():
                print(f"     {key}: {value}")
    nic_selector = input(f"Select NIC 1-{len(nic_names)} (Enter to cancel):")
    if nic_selector == "":
        return
    if nic_selector.isdigit() and 1 <= int(nic_selector) <= len(nic_names):
        nic_name = nic_names[int(nic_selector) - 1]
        ipaddr = nics[nic_name]["ip"]
        print(f"NIC set to {nic_name}, ipaddr is {ipaddr}")
    else:
        print(f"Invalid input: Please enter a number between 1 and {len(nic_names)}.")

nics = get_active_nics() #only NICs with an active connection
if len(nics) == 0:
    print(f"None available NICs found. Please connect a NIC to the computer and try again.")
    sys.exit()
if args.nic:
    if args.nic not in nics:
        print(f"NIC '{args.nic}' not found or not connected. Active NICs: {', '.join(nics)}")
        sys.exit()
    ipaddr = nics[args.nic]["ip"]
else:
    ipaddr = nics[pick_default_nic(nics)]["ip"] #default IPv4 address
#verbose output
if args.verbose == True:
    print(f"Available NICs found: {nics}")
    print(f"The set ipaddr is {ipaddr} and portnum is {portnum}")

def menu():
    print("Battery Server Menu:")
    print("[1]. Start Battery Server")
    print("[2]. Set Custom Port number")
    if len(nics) >= 2: #atleast two or more NICs. Otherwise the preffered NIC will be always the Ethernet NIC and not WIFI. Are there multiple connected RJ45 NICs the highest bandwidth is selected otherwise the one with the highest MAC-address number is selected. If there are multiple connected WIFI NICs the one with the highest priority is selected. If there are multiple connected RJ45 and WIFI NICs the RJ45 NIC with the highest bandwidth is selected otherwise the one with the highest priority is selected.
        print("[3]. Set specific NIC to obtain IP address from")
    print(f"[{exit_num}]. Exit the program") #exit is 4 when the NIC option is shown, otherwise 3

exit_num = "4" if len(nics) >= 2 else "3"
while True:
    menu()
    menu_selector = input("Enter option 1, 2, 3, or 4:" if exit_num == "4" else "Enter option 1, 2, or 3:")
    if menu_selector == "1":
        break
    elif menu_selector == "2":
        try:
            port_input = int(input("port number:")) #checked first, so an invalid number never overwrites portnum
            if 1 <= port_input <= 65535:
                portnum = port_input
                print(f"Port number set to {portnum}")
            else:
                print("Invalid input: Port Number must be between 1 and 65535.")
        except ValueError as e:
            print(f"Invalid input: Port must be an integer, using only the digits. Verbose:{e}")
    elif menu_selector == "3" and exit_num == "4":
        select_nic()
    elif menu_selector == exit_num:
        print("Exiting program.")
        sys.exit()
    else:
        print("Invalid range. Please enter 1, 2, 3, or 4." if exit_num == "4" else "Invalid range. Please enter 1, 2, or 3.")

app = Flask(__name__)

def get_battery_percent():
    #0.0 when there is no battery or no charge info, instead of an HTTP 500 error.
    battery = psutil.sensors_battery()
    if battery is None or battery.percent is None:
        return 0.0
    return float(battery.percent)

@app.route("/battery_raw")
def battery_raw():
    return str(get_battery_percent()), 200, {"Content-Type": "text/plain"}

@app.route("/")
def root():
    """Default route for quick browser test."""
    return f"Battery: {get_battery_percent()}%"

#0.0.0.0 = listen on every NIC AND on 127.0.0.1, so Stormworks (localhost only) and other devices (ipaddr) both reach it.
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as port_test: #check the port is free before saying "started"
    try:
        port_test.bind(("0.0.0.0", portnum))
    except OSError as e:
        print(f"Could not start server: port {portnum} is already in use. Pick another with option 2 or --port. Verbose:{e}")
        sys.exit(1)
print(f"Server started successfully on http://{ipaddr}:{portnum} and http://127.0.0.1:{portnum} (Ctrl+C to stop)")
app.run(host="0.0.0.0", port=portnum)