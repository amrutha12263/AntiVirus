import os
import threading
import hashlib
import json
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
import random
import time

# -------------------------
# Splash / Welcome Screen
# -------------------------
def show_splash():
    splash = tk.Tk()
    splash.overrideredirect(True)
    splash.configure(bg="#000000")

    # Center splash window
    window_width = 420
    window_height = 200
    screen_width = splash.winfo_screenwidth()
    screen_height = splash.winfo_screenheight()
    x = int((screen_width / 2) - (window_width / 2))
    y = int((screen_height / 2) - (window_height / 2))
    splash.geometry(f"{window_width}x{window_height}+{x}+{y}")

    title = tk.Label(
        splash,
        text="🛡 Guardian Shield",
        fg="#00FF00",
        bg="#000000",
        font=("Consolas", 20, "bold")
    )
    title.pack(pady=(36, 6))

    subtitle = tk.Label(
        splash,
        text="Dev Amrutha | Security Suite",
        fg="#00FF00",
        bg="#000000",
        font=("Consolas", 12)
    )
    subtitle.pack()

    loading_label = tk.Label(splash, text="", fg="#00FF00", bg="#000000", font=("Consolas", 11))
    loading_label.pack(pady=18)

    # Animate for ~3 seconds then open main app
    def animate_dots(i=0):
        if i < 15:
            loading_label.config(text="Loading" + "." * (i % 4))
            splash.after(200, animate_dots, i + 1)
        else:
            splash.destroy()
            open_main_app()

    animate_dots()
    splash.mainloop()


# -------------------------
# Helper: Save Example DB
# -------------------------
def save_example_db(file_path):
    """Create a small sample malware hash DB for testing."""
    if not file_path:
        return  # user cancelled

    sample_data = {
        "44d88612fea8a8f36de82e1278abb02f": "EICAR-Test-File",
        "098f6bcd4621d373cade4e832627b4f6": "FakeVirus.Demo",
        "e99a18c428cb38d5f260853678922e03": "Trojan.Generic.Sample"
    }

    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(sample_data, f, indent=4)
        messagebox.showinfo("Success", f"✅ Example DB saved to:\n{file_path}")
    except Exception as e:
        messagebox.showerror("Error", f"❌ Failed to save example DB:\n{e}")


# -------------------------
# Main App
# -------------------------
def open_main_app():
    # --- Configuration ---
    ROOT_BG = "#1e1e1e"
    BTN_HOVER_BG = "#3c3f41"

    # Create root window
    root = tk.Tk()
    root.title("🛡 Guardian Shield")
    root.geometry("760x540")
    root.config(bg=ROOT_BG)

    # --- Globals inside main app ---
    selected_path = tk.StringVar()
    infected_files = []
    scanning = {"running": False}  # dict used to allow modification in nested scopes
    known_malware_hashes = {}
    whitelist = set()
    self_dir = os.path.dirname(os.path.abspath(__file__))

    # --- UI Elements will be referenced below; create placeholders for those used by helpers ---
    text_area = None  # will be assigned after widget creation
    hacker_progress = None  # assigned later

    # -------------------------
    # Logging helper
    # -------------------------
    def log_message(msg):
        nonlocal text_area
        text_area.insert(tk.END, msg + "\n")
        text_area.see(tk.END)
        root.update_idletasks()

    # -------------------------
    # Hash DB helpers
    # -------------------------
    def load_default_hash_db():
        return {
            "44d88612fea8a8f36de82e1278abb02f": "EICAR Test File (Demo)",
            "e99a18c428cb38d5f260853678922e03": "Fake Trojan Sample (Demo)",
            "098f6bcd4621d373cade4e832627b4f6": "Fake Virus Sample (Demo)"
        }

    def load_hash_db_from_file(path):
        nonlocal known_malware_hashes
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("Invalid format — JSON must map hash → description.")
            known_malware_hashes = {k.lower().strip(): str(v) for k, v in data.items()}
            log_message(f"✅ Loaded hash DB: {path} ({len(known_malware_hashes)} entries)")
            messagebox.showinfo("Hash DB Loaded", f"{len(known_malware_hashes)} malware hashes imported.")
        except Exception as e:
            messagebox.showerror("Error Loading DB", f"Failed to load DB:\n{e}")

    def calculate_file_hash_sha256(file_path):
        try:
            h = hashlib.sha256()
            with open(file_path, "rb") as f:
                for block in iter(lambda: f.read(65536), b""):
                    h.update(block)
            return h.hexdigest().lower()
        except Exception:
            return None

    # -------------------------
    # Whitelist helpers
    # -------------------------
    def add_to_whitelist():
        path = filedialog.askopenfilename(title="Select file or folder to whitelist")
        if path:
            whitelist.add(os.path.abspath(path))
            log_message(f"🔒 Whitelisted: {path}")

    def is_whitelisted(path):
        ap = os.path.abspath(path)
        for w in whitelist:
            if ap == w or ap.startswith(w + os.sep):
                return True
        return False

    # -------------------------
    # Hacker-Themed Progress Bar (Final Visual Version)
    # -------------------------
    class HackerProgress:
        def __init__(self, parent, width=680, height=22, bg="#000000"):
            self.parent = parent
            self.width = width
            self.height = height
            self.bg = bg
            self.running = False
            self.offset = 0
            self.speed = 6
            self.animation_job = None

            # Canvas for the green bar animation
            self.canvas = tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0)
            self.canvas.pack(pady=(10, 2))

            # Text under the progress bar (packed in same parent for consistent layout)
            text_frame = tk.Frame(parent, bg=ROOT_BG)
            text_frame.pack(pady=(0, 10))

            self.percent_label = tk.Label(text_frame, text="0%", fg="#00FF00", bg=ROOT_BG,
                                          font=("Consolas", 11, "bold"))
            self.percent_label.pack(side="left", padx=5)

            self.status_label = tk.Label(text_frame, text="READY", fg="#00FF00", bg=ROOT_BG,
                                         font=("Consolas", 11, "bold"))
            self.status_label.pack(side="left", padx=10)

            # Random bars preset
            self.bars = [(x, random.uniform(0.3, 1.0)) for x in range(0, width, 8)]

        def _animate(self):
            if not self.running:
                return

            self.canvas.delete("bar")
            w = self.width

            for x, hf in self.bars:
                xpos = (x + self.offset) % (w + 16) - 8
                hbar = int(self.height * hf)
                y1 = (self.height - hbar) // 2
                y2 = y1 + hbar

                intensity = int(120 + 135 * hf)
                head_factor = ((x + self.offset) % 40) / 40.0
                col_val = min(255, int(intensity + 80 * head_factor))
                color = f"#{0:02x}{col_val:02x}{0:02x}"
                self.canvas.create_rectangle(xpos, y1, xpos + 6, y2,
                                             fill=color, outline="", tags="bar")

            self.offset += self.speed
            pct = abs((self.offset // 3) % 101)
            self.percent_label.config(text=f"{pct}%")
            self.status_label.config(text="SCANNING...")

            # schedule next frame and keep job id for cancellation
            self.animation_job = self.parent.after(60, self._animate)

        def start(self):
            if not self.running:
                self.running = True
                self.offset = 0
                self.percent_label.config(text="0%")
                self.status_label.config(text="SCANNING...")
                self._animate()

        def stop(self):
            if self.running:
                self.running = False
                if self.animation_job:
                    try:
                        self.parent.after_cancel(self.animation_job)
                    except Exception:
                        pass
                    self.animation_job = None
                self.percent_label.config(text="100%")
                self.status_label.config(text="SCAN COMPLETE ✅")

    # -------------------------
    # Scanning logic
    # -------------------------
    def check_file(file_path, virus_signatures):
        try:
            if is_whitelisted(file_path):
                return
            if os.path.abspath(file_path).startswith(os.path.abspath(self_dir) + os.sep):
                return
        except Exception:
            pass

        # Hash-based check
        file_hash = calculate_file_hash_sha256(file_path)
        if file_hash and file_hash in known_malware_hashes:
            desc = known_malware_hashes[file_hash]
            infected_files.append(file_path)
            log_message(f"⚠ HASH MATCH: {file_path} → {desc}")
            return

        # Text signature fallback
        try:
            with open(file_path, "r", errors="ignore") as f:
                data = f.read().lower()
                for sig in virus_signatures:
                    if sig in data:
                        infected_files.append(file_path)
                        log_message(f"⚠ SIGNATURE FOUND: {file_path} → '{sig}'")
                        return
        except Exception:
            return

    def perform_scan(folder, deep=False):
        scanning["running"] = True
        infected_files.clear()
        virus_signatures = ["virus", "trojan", "malware", "hacktool", "worm", "keylogger"]

        text_area.delete(1.0, tk.END)
        log_message(f"🔍 Scanning: {folder}")
        hacker_progress.start()

        try:
            file_count = 0
            if deep:
                for root_dir, dirs, files in os.walk(folder):
                    for file in files:
                        file_path = os.path.join(root_dir, file)
                        check_file(file_path, virus_signatures)
                        file_count += 1
            else:
                for file in os.listdir(folder):
                    file_path = os.path.join(folder, file)
                    if os.path.isfile(file_path):
                        check_file(file_path, virus_signatures)
                        file_count += 1

            hacker_progress.stop()
            scanning["running"] = False

            if infected_files:
                log_message(f"\n⚠ Found {len(infected_files)} infected files out of {file_count} scanned!\n")
                messagebox.showwarning("Scan Complete", f"{len(infected_files)} infected files detected.")
            else:
                log_message(f"\n✅ Scan complete — {file_count} files, none infected.\n")
                messagebox.showinfo("Scan Complete", f"No infected files found in {file_count} scanned.")
        except Exception as e:
            hacker_progress.stop()
            scanning["running"] = False
            log_message(f"❌ Error during scan: {e}")

    def start_scan(deep=False):
        folder = selected_path.get()
        if not folder:
            messagebox.showwarning("Warning", "Please select a folder first!")
            return
        if scanning["running"]:
            messagebox.showinfo("Info", "A scan is already running.")
            return
        threading.Thread(target=perform_scan, args=(folder, deep), daemon=True).start()

    def delete_files():
        if not infected_files:
            messagebox.showinfo("Info", "No infected files to delete.")
            return
        confirm = messagebox.askyesno("Confirm", f"Delete {len(infected_files)} infected files?")
        if not confirm:
            return
        deleted = 0
        for fpath in list(infected_files):
            try:
                if is_whitelisted(fpath):
                    log_message(f"🔒 Skipped (whitelisted): {fpath}")
                    continue
                if os.path.abspath(fpath).startswith(os.path.abspath(self_dir) + os.sep):
                    log_message(f"🔒 Skipped (protected): {fpath}")
                    continue
                os.remove(fpath)
                deleted += 1
                infected_files.remove(fpath)
                log_message(f"🗑 Deleted: {fpath}")
            except Exception as e:
                log_message(f"❌ Failed to delete {fpath}: {e}")
        messagebox.showinfo("Deleted", f"Deleted {deleted} infected files.")

    # -------------------------
    # UI Layout
    # -------------------------
    # Header with centered container
    header_frame = tk.Frame(root, bg=ROOT_BG)
    header_frame.pack(fill="x", pady=8, padx=12)
    
    # Center container for title and subtitle
    title_container = tk.Frame(header_frame, bg=ROOT_BG)
    title_container.pack(expand=True, fill="x", pady=(0, 4))
    
    title_label = tk.Label(title_container, text="🛡 Guardian Shield", font=("Helvetica", 20, "bold"),
                           bg=ROOT_BG, fg="#61dafb")
    title_label.pack()

    # 3-dot menu
    menu_button = tk.Menubutton(header_frame, text="⋮", font=("Arial", 16), bg=ROOT_BG, fg="#61dafb",
                                relief="flat", activebackground=BTN_HOVER_BG)
    menu = tk.Menu(menu_button, tearoff=0, bg="#2d2d2d", fg="white", activebackground="#3c3f41")
    menu.add_command(label="📥 Load Hash DB", command=lambda: load_hash_db_from_file(filedialog.askopenfilename(filetypes=[("JSON files","*.json")])))
    menu.add_command(label="✍ Save Example DB", command=lambda: save_example_db(filedialog.asksaveasfilename(defaultextension=".json")))
    menu.add_command(label="🔒 Add to Whitelist", command=add_to_whitelist)
    menu_button["menu"] = menu
    menu_button.pack(side="right")

    # Buttons frame (centered)
    btn_frame = tk.Frame(root, bg=ROOT_BG)
    btn_frame.pack(pady=8, anchor="center")

    def make_button(parent, text, color, cmd):
        b = tk.Button(parent, text=text, font=("Arial", 12, "bold"),
                      bg=color, fg="white", activebackground=BTN_HOVER_BG,
                      relief="flat", padx=12, pady=6, command=cmd)
        def on_enter(e):
            b["background"] = BTN_HOVER_BG
        def on_leave(e):
            b["background"] = color
        b.bind("<Enter>", on_enter)
        b.bind("<Leave>", on_leave)
        return b

    select_btn = make_button(btn_frame, "📂 Select Folder", "#007acc", lambda: selected_path.set(filedialog.askdirectory()))
    select_btn.grid(row=0, column=0, padx=6, pady=4)

    quick_btn = make_button(btn_frame, "⚡ Quick Scan", "#21ba45", lambda: start_scan(False))
    quick_btn.grid(row=0, column=1, padx=6, pady=4)

    full_btn = make_button(btn_frame, "🔍 Full Scan", "#f39c12", lambda: start_scan(True))
    full_btn.grid(row=0, column=2, padx=6, pady=4)

    del_btn = make_button(btn_frame, "🗑 Delete Infected", "#db2828", delete_files)
    del_btn.grid(row=0, column=3, padx=6, pady=4)

    # Progress widget
    hacker_progress = HackerProgress(root, width=680, height=22)

    # Selected folder label (centered)
    selected_label = tk.Label(root, textvariable=selected_path, bg=ROOT_BG, fg="#dcdcdc")
    selected_label.pack(padx=12, pady=(4, 0))

    # Log area
    text_area = scrolledtext.ScrolledText(root, width=92, height=18, bg="#252526", fg="#d4d4d4",
                                          font=("Consolas", 10), insertbackground="white")
    text_area.pack(padx=12, pady=12)

    # Footer
    footer = tk.Label(root, text="© 2025 Guardian Shield | Developed by Rupesh Kumar",
                      bg=ROOT_BG, fg="#888", font=("Arial", 9))
    footer.pack(side="bottom", pady=6)

    # Load sample DB so functionality works immediately
    known_malware_hashes = load_default_hash_db()

    # Start the main event loop
    root.mainloop()


# Run: show splash first (which will call open_main_app)
if __name__ == "__main__":
    show_splash()
