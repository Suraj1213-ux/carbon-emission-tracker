import psutil, time, threading, json
from datetime import date
from plyer import notification

try:
    import tkinter as tk
    from tkinter import ttk, font
    from tkinter import messagebox
    from ttkthemes import ThemedStyle
except ImportError:
    tk = None

# --- Configuration and Core Functions (No Changes Here) ---
# ... (load_config, save_config, get_net_delta, and monitor functions are the same) ...
# NOTE: To keep this response clear, the unchanged functions are omitted.
# Please copy the full code block below which includes everything.

# --- The full, corrected script ---
import psutil, time, threading, json
from datetime import date
from plyer import notification

try:
    import tkinter as tk
    from tkinter import ttk, font
    from tkinter import messagebox
    from ttkthemes import ThemedStyle
except ImportError:
    tk = None

# --- Configuration ---
CO2_PER_MB_GRAMS = 0.1
CO2_PER_CPU_PERCENT_MIN = 0.02
CONFIG_FILE = "desktop_monitor_config.json"
POLL_INTERVAL = 2.0

def load_config():
    try:
        with open(CONFIG_FILE, 'r') as f: return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"limit_grams": 100.0, "alert_shown_date": ""}

def save_config(config):
    with open(CONFIG_FILE, 'w') as f: json.dump(config, f, indent=2)

def get_net_delta(prev_net_io):
    net_io = psutil.net_io_counters()
    sent_delta = net_io.bytes_sent - prev_net_io.bytes_sent
    recv_delta = net_io.bytes_recv - prev_net_io.bytes_recv
    return net_io, max(0, sent_delta), max(0, recv_delta)

def monitor(stop_event, report_callback):
    cumulative_total_grams = 0.0
    process_grams_total = {}
    prev_net_io = psutil.net_io_counters()
    last_time = time.time()
    while not stop_event.is_set():
        time.sleep(POLL_INTERVAL)
        now = time.time()
        elapsed = now - last_time
        last_time = now
        all_procs = list(psutil.process_iter(['pid', 'name', 'cpu_percent']))
        total_cpu_this_interval = sum(p.info['cpu_percent'] for p in all_procs)
        prev_net_io, sent_bytes, recv_bytes = get_net_delta(prev_net_io)
        net_mb_delta = (sent_bytes + recv_bytes) / (1024 * 1024)
        net_grams_this_interval = net_mb_delta * CO2_PER_MB_GRAMS
        grams_this_interval = {}
        total_grams_this_interval = 0
        minutes = elapsed / 60.0
        for p in all_procs:
            pid = p.info['pid']
            cpu_pct = p.info['cpu_percent']
            cpu_grams = cpu_pct * minutes * CO2_PER_CPU_PERCENT_MIN
            net_share = (cpu_pct / total_cpu_this_interval) if total_cpu_this_interval > 0 else 0
            net_grams = net_grams_this_interval * net_share
            g = cpu_grams + net_grams
            if g > 0:
                grams_this_interval[pid] = g
                process_grams_total[pid] = process_grams_total.get(pid, 0) + g
                total_grams_this_interval += g
        cumulative_total_grams += total_grams_this_interval
        report_callback(process_grams_total, cumulative_total_grams, grams_this_interval)
        config = load_config()
        today_str = str(date.today())
        if cumulative_total_grams > config.get("limit_grams", 100.0) and config.get("alert_shown_date") != today_str:
            root.after(0, show_limit_alert)
            config["alert_shown_date"] = today_str
            save_config(config)

# --- FIX: This function now forces the alert to the front ---
def show_limit_alert():
    # Bring the window to the front and make it "always on top"
    root.attributes('-topmost', True)
    root.deiconify() # Un-minimize the window if it was minimized
    
    messagebox.showinfo(
        "Carbon Limit Reached",
        "Your daily quota for carbon emission is at its limit. Click OK to continue."
    )
    
    # Return the window to its normal state
    root.attributes('-topmost', False)

def start_ui():
    if tk is None:
        print("Required libraries not found. Please run: pip install ttkthemes")
        return
    global root
    root = tk.Tk()
    root.title("Desktop Carbon Monitor")
    root.geometry("480x550")
    style = ThemedStyle(root)
    style.set_theme("arc")
    root.configure(background=style.lookup('TFrame', 'background'))
    title_font = font.Font(family="Segoe UI", size=16, weight="bold")
    label_font = font.Font(family="Segoe UI", size=10)
    total_font = font.Font(family="Segoe UI", size=24, weight="bold")
    main_frame = ttk.Frame(root, padding="15")
    main_frame.pack(fill="both", expand=True)
    config = load_config()
    ttk.Label(main_frame, text="Estimated Device CO₂", font=title_font).pack()
    total_var = tk.StringVar(value="0.000 g")
    total_lbl = ttk.Label(main_frame, textvariable=total_var, font=total_font, padding=(0, 5, 0, 10))
    total_lbl.pack()
    progress = ttk.Progressbar(main_frame, orient="horizontal", length=400, mode="determinate")
    progress.pack(fill="x", pady=5)
    settings_frame = ttk.Frame(main_frame, padding=(0, 10))
    settings_frame.pack(fill="x")
    ttk.Label(settings_frame, text="Daily Limit (g):", font=label_font).pack(side="left", padx=(0, 5))
    limit_var = tk.StringVar(value=str(config.get("limit_grams", 100.0)))
    limit_entry = ttk.Entry(settings_frame, textvariable=limit_var, width=10)
    limit_entry.pack(side="left", padx=5)
    def on_save_limit():
        try:
            new_limit = float(limit_var.get())
            if new_limit <= 0:
                messagebox.showerror("Invalid Input", "Limit must be a positive number.")
                return
            conf = load_config()
            conf["limit_grams"] = new_limit
            save_config(conf)
            current_total_str = total_var.get().split(' ')[0]
            current_total = float(current_total_str)
            today_str = str(date.today())
            if current_total > new_limit and conf.get("alert_shown_date") != today_str:
                show_limit_alert()
                conf["alert_shown_date"] = today_str
                save_config(conf)
        except (ValueError, IndexError):
            messagebox.showerror("Invalid Input", "Please enter a valid number.")
    save_button = ttk.Button(settings_frame, text="Save", command=on_save_limit, style='Accent.TButton')
    save_button.pack(side="left", padx=5)
    def on_reset_alert():
        conf = load_config()
        conf["alert_shown_date"] = ""
        save_config(conf)
        messagebox.showinfo("Alert Reset", "The daily limit alert has been reset.")
    reset_button = ttk.Button(settings_frame, text="Reset Alert", command=on_reset_alert)
    reset_button.pack(side="left", padx=5)
    tree_frame = ttk.Frame(main_frame, padding=(0, 15, 0, 0))
    tree_frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(tree_frame, columns=("pid", "total_grams", "interval_grams"), show="headings")
    tree.heading("pid", text="Process")
    tree.heading("total_grams", text="Total g CO₂")
    tree.heading("interval_grams", text="Last Interval g CO₂")
    tree.column("total_grams", width=120, anchor="e")
    tree.column("interval_grams", width=140, anchor="e")
    tree.pack(side="left", fill="both", expand=True)
    scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    def update_ui(process_grams, total, interval_grams):
        total_var.set(f"{total:.3f} g")
        try: current_limit = float(limit_var.get())
        except ValueError: current_limit = 100.0
        pct = (total / current_limit) * 100
        progress['value'] = min(100, pct)
        if pct < 50: total_lbl.configure(style='green.TLabel')
        elif pct < 85: total_lbl.configure(style='orange.TLabel')
        else: total_lbl.configure(style='red.TLabel')
        style.configure('green.TLabel', foreground='#4CAF50')
        style.configure('orange.TLabel', foreground='#FF9800')
        style.configure('red.TLabel', foreground='#F44336')
        tree.delete(*tree.get_children())
        items = sorted(process_grams.items(), key=lambda x: x[1], reverse=True)[:50]
        for pid, total_g in items:
            try: name = f"{psutil.Process(pid).name()} ({pid})"
            except psutil.NoSuchProcess: name = f"Ended ({pid})"
            interval_g = interval_grams.get(pid, 0)
            tree.insert("", "end", values=(name, f"{total_g:.4f}", f"{interval_g:.5f}"))
    stop_event = threading.Event()
    th = threading.Thread(target=monitor, args=(stop_event, lambda *args: root.after(0, update_ui, *args)), daemon=True)
    th.start()
    def on_close():
        stop_event.set()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()

if __name__ == "__main__":
    start_ui()