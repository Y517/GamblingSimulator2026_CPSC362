"""
Lucky Lounge - Gambling Simulator
---------------------------------
Asset-driven version. Drop files into the assets/ folder and they are picked up
automatically. Anything missing is skipped gracefully (emoji / drawn shapes /
silence), so the game always runs.

Optional packages:
    pip install pillow pygame
    - pillow : image scaling, background image, nicer icons
    - pygame : sound playback (overlapping sounds + looping)

Expected layout:
    assets/sounds : click.wav win.wav lose.wav car_engine.wav slot_spin.wav wheel_spin.wav
    assets/images : logo.png icon.png icon.ico background.png
                    red_car.png blue_car.png green_car.png yellow_car.png purple_car.png
                    cherry.png lemon.png bell.png star.png seven.png
"""

import math
import os
import random
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

try:
    from PIL import Image, ImageOps, ImageTk
except ImportError:  # Pillow is optional
    Image = ImageOps = ImageTk = None

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame
except ImportError:  # pygame is optional
    pygame = None

STARTING_MONEY = 1000.0

# 3-Picture game payouts (multiplier of the bet, stake included).
# With 5 symbols: 3-of-a-kind hits 4% of spins, a pair 48%, no match 48%.
# 10x * 0.04 + 1x * 0.48 = 0.88  ->  you get back ~88% of what you bet over time.
SLOT_JACKPOT_MULT = 10
SLOT_PAIR_MULT = 1

APP_ID = "luckylounge.gamblingsim.1"


def _base_dir():
    if getattr(sys, "frozen", False):  # PyInstaller
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


BASE_DIR = _base_dir()
SOUND_DIR = BASE_DIR / "assets" / "sounds"
IMAGE_DIR = BASE_DIR / "assets" / "images"

T = {  # theme
    "bg": "#12151c",
    "panel": "#1c212b",
    "panel2": "#2a303c",
    "select": "#3d4a63",
    "text": "#f2f2f2",
    "muted": "#9aa5b5",
    "gold": "#f1c40f",
    "gold_hover": "#ffd84d",
    "win": "#2ecc71",
    "lose": "#e74c3c",
}
FONT = "Segoe UI"


# =====================================================================
# Sound
# =====================================================================
class SoundManager:
    NAMES = ["click", "win", "lose", "car_engine", "slot_spin", "wheel_spin"]

    def __init__(self):
        self.enabled = True
        self.volume = 0.7
        self.sounds = {}
        self.available = False

        if pygame is None:
            return
        try:
            pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
        except pygame.error:
            return

        self.available = True
        for name in self.NAMES:
            path = SOUND_DIR / f"{name}.wav"
            if path.exists():
                try:
                    self.sounds[name] = pygame.mixer.Sound(str(path))
                except pygame.error:
                    pass
        self.set_volume(self.volume)

    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, value))
        for snd in self.sounds.values():
            snd.set_volume(self.volume)

    def play(self, name, loop=False):
        if not self.enabled:
            return
        snd = self.sounds.get(name)
        if snd:
            snd.play(loops=-1 if loop else 0)

    def stop(self, name):
        snd = self.sounds.get(name)
        if snd:
            snd.stop()

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled and self.available:
            pygame.mixer.stop()
        return self.enabled

    def shutdown(self):
        if self.available:
            pygame.mixer.quit()


# =====================================================================
# App
# =====================================================================
class GamblingApp:
    # race layout
    TRACK_W, LANE_H = 780, 56
    START_X, FINISH_X = 14, 735

    def __init__(self, root):
        self.root = root
        self.root.title("Lucky Lounge - Gambling Simulator")
        self.root.geometry("1000x760")
        self.root.minsize(900, 700)
        self.root.configure(bg=T["bg"])

        self.sound = SoundManager()
        self.images = {}          # cache (keeps references alive)
        self.money = STARTING_MONEY
        self.busy = False         # True while a round is animating

        self.cars = [
            ("Red", "#e74c3c"),
            ("Blue", "#3498db"),
            ("Green", "#2ecc71"),
            ("Yellow", "#f1c40f"),
            ("Purple", "#9b59b6"),
        ]
        # (emoji fallback, image file)
        self.symbols = [
            ("🍒", "cherry.png"),
            ("🍋", "lemon.png"),
            ("🔔", "bell.png"),
            ("⭐", "star.png"),
            ("7️⃣", "seven.png"),
        ]

        self.bg_pil = self.open_pil("background.png")
        self._bg_size = None
        self._bg_photo = None

        self.money_var = tk.StringVar()
        self.update_money()

        self.set_app_icon()
        self.build_header()
        self.build_menu()
        self.show_home()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- asset helpers ----------

    def open_pil(self, name):
        path = IMAGE_DIR / name
        if Image is None or not path.exists():
            return None
        try:
            return Image.open(path).convert("RGBA")
        except Exception:
            return None

    def load_image(self, name, size=None, fit=False):
        """Return a PhotoImage or None. size=(w,h); fit keeps aspect ratio."""
        key = (name, size, fit)
        if key in self.images:
            return self.images[key]

        photo = None
        path = IMAGE_DIR / name
        if path.exists():
            try:
                if Image is not None:
                    img = Image.open(path).convert("RGBA")
                    if size:
                        if fit:
                            img.thumbnail(size, Image.LANCZOS)
                        else:
                            img = img.resize(size, Image.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                else:
                    photo = tk.PhotoImage(file=str(path))  # no scaling without Pillow
            except Exception:
                photo = None
        self.images[key] = photo
        return photo

    def set_app_icon(self):
        ico = IMAGE_DIR / "icon.ico"
        if sys.platform == "win32" and ico.exists():
            try:
                self.root.iconbitmap(str(ico))
                return
            except tk.TclError:
                pass
        icon = self.load_image("icon.png", (64, 64), fit=True) or \
            self.load_image("logo.png", (64, 64), fit=True)
        if icon:
            self.root.iconphoto(True, icon)

    # ---------- widget helpers ----------

    def label(self, parent, text="", size=12, bold=False, fg=None, bg=None, **kw):
        return tk.Label(
            parent, text=text,
            font=(FONT, size, "bold" if bold else "normal"),
            fg=fg or T["text"], bg=bg or T["panel"], **kw
        )

    def button(self, parent, text, command, kind="normal", sound="click", **kw):
        palette = {
            "normal":  ("#3a4252", "#ffffff", "#4c576b"),
            "menu":    ("#2a303c", "#ffffff", "#3b4455"),
            "primary": (T["gold"], "#1b1b1b", T["gold_hover"]),
            "danger":  ("#c0392b", "#ffffff", "#e74c3c"),
        }
        bg, fg, hover = palette[kind]
        padx = kw.pop("padx", 14)
        pady = kw.pop("pady", 8)
        font = kw.pop("font", (FONT, 11, "bold"))

        def handler():
            if sound:
                self.sound.play(sound)
            command()

        btn = tk.Button(
            parent, text=text, command=handler,
            bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
            disabledforeground="#777777",
            relief="flat", bd=0, cursor="hand2",
            font=font, padx=padx, pady=pady, **kw
        )

        def on_enter(_):
            if str(btn["state"]) != "disabled":
                btn.config(bg=hover)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", lambda _: btn.config(bg=bg))
        return btn

    def goto(self, fn):
        """Navigate/save/load, but not while a round is running."""
        if self.busy:
            messagebox.showinfo("Round in progress",
                                "Please wait for the current round to finish.")
            return
        fn()

    # ---------- header / menu / screens ----------

    def build_header(self):
        header = tk.Frame(self.root, bg="#0c0f14", height=70)
        header.pack(fill="x")
        header.pack_propagate(False)

        icon = self.load_image("icon.png", (44, 44), fit=True) or \
            self.load_image("logo.png", (120, 44), fit=True)
        if icon:
            tk.Label(header, image=icon, bg="#0c0f14").pack(side="left", padx=(18, 6))

        tk.Label(header, text="LUCKY LOUNGE", font=(FONT, 22, "bold"),
                 fg=T["gold"], bg="#0c0f14").pack(side="left", padx=8)

        tk.Label(header, textvariable=self.money_var, font=(FONT, 18, "bold"),
                 fg=T["gold"], bg="#0c0f14").pack(side="right", padx=20)

        # volume + mute
        self.mute_btn = self.button(
            header, "🔊", self.toggle_sound, kind="menu", sound=None, padx=8, pady=4
        )
        self.mute_btn.pack(side="right", padx=(0, 6))

        vol = tk.Scale(
            header, from_=0, to=100, orient="horizontal", length=90,
            showvalue=False, bg="#0c0f14", fg=T["text"], troughcolor="#2a303c",
            highlightthickness=0, bd=0, sliderrelief="flat",
            command=lambda v: self.sound.set_volume(int(v) / 100)
        )
        vol.set(int(self.sound.volume * 100))
        vol.pack(side="right", padx=(0, 4))

    def toggle_sound(self):
        on = self.sound.toggle()
        self.mute_btn.config(text="🔊" if on else "🔇")
        if on:
            self.sound.play("click")

    def build_menu(self):
        menu = tk.Frame(self.root, bg="#161a22")
        menu.pack(fill="x")

        items = [
            ("🏠 Home", self.show_home),
            ("🏎 Car Race", self.show_car_race),
            ("🎰 3-Picture", self.show_picture_game),
            ("🎡 Color Wheel", self.show_color_wheel),
            ("💾 Save", self.save_game),
            ("📂 Load", self.load_game),
        ]
        for text, fn in items:
            self.button(menu, text, lambda f=fn: self.goto(f), kind="menu",
                        pady=6).pack(side="left", padx=3, pady=6)

    def clear_screen(self):
        if hasattr(self, "game_frame"):
            self.game_frame.destroy()

        self.game_frame = tk.Frame(self.root, bg=T["bg"])
        self.game_frame.pack(fill="both", expand=True)

        # optional background image behind everything
        self.bg_label = tk.Label(self.game_frame, bg=T["bg"])
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
        self._bg_size = None
        if self.bg_pil is not None:
            self.game_frame.bind("<Configure>", self._resize_bg)
        else:
            plain = self.load_image("background.png")  # works without Pillow
            if plain:
                self.bg_label.config(image=plain)

        # central card that holds the game UI
        self.content = tk.Frame(
            self.game_frame, bg=T["panel"],
            highlightbackground=T["gold"], highlightthickness=1
        )
        self.content.pack(expand=True, padx=30, pady=18, ipadx=20, ipady=10)

    def _resize_bg(self, event):
        size = (event.width, event.height)
        if size == self._bg_size or event.width < 2 or event.height < 2:
            return
        self._bg_size = size
        fitted = ImageOps.fit(self.bg_pil, size, Image.LANCZOS)
        self._bg_photo = ImageTk.PhotoImage(fitted)
        self.bg_label.config(image=self._bg_photo)

    def title(self, text, subtitle=None):
        self.label(self.content, text, 24, True, fg=T["gold"]).pack(pady=(14, 2))
        if subtitle:
            self.label(self.content, subtitle, 11, fg=T["muted"]).pack(pady=(0, 12))

    # ---------- money / bets ----------

    def update_money(self):
        self.money_var.set(f"Balance: ${self.money:,.2f}")

    def money_amount(self, entry):
        try:
            amount = float(entry.get())
            if amount <= 0:
                raise ValueError
            if amount > self.money:
                messagebox.showerror("Invalid Bet", "You do not have enough money.")
                return None
            return round(amount, 2)
        except ValueError:
            messagebox.showerror("Invalid Bet", "Enter a positive betting amount.")
            return None

    def bet_controls(self, parent, default="50"):
        """Bet entry + quick chips. Returns (frame, entry)."""
        frame = tk.Frame(parent, bg=T["panel"])
        self.label(frame, "Bet $", 12, True).pack(side="left", padx=(0, 6))

        entry = tk.Entry(
            frame, width=9, font=(FONT, 13), justify="center",
            bg="#0f1319", fg=T["text"], insertbackground=T["text"],
            relief="flat", highlightthickness=1,
            highlightbackground="#3a4252", highlightcolor=T["gold"]
        )
        entry.insert(0, default)
        entry.pack(side="left", padx=4, ipady=4)

        def current():
            try:
                return float(entry.get())
            except ValueError:
                return 0.0

        def put(value):
            entry.delete(0, "end")
            entry.insert(0, f"{max(value, 0):g}" if value == int(value) else f"{value:.2f}")

        chips = [
            ("10", lambda: put(10)),
            ("100", lambda: put(100)),
            ("½", lambda: put(round(current() / 2, 2))),
            ("2×", lambda: put(round(current() * 2, 2))),
            ("Max", lambda: put(round(self.money, 2))),
        ]
        for text, fn in chips:
            self.button(frame, text, fn, kind="normal", padx=8, pady=3,
                        font=(FONT, 10, "bold")).pack(side="left", padx=2)
        return frame, entry

    def settle(self, won, payout=0.0, label=None, message=""):
        """Common end-of-round handling: money, sound, colour, unlock."""
        if won:
            self.money += payout
            self.sound.play("win")
        else:
            self.sound.play("lose")
        if label is not None:
            label.config(text=message, fg=T["win"] if won else T["lose"])
        self.update_money()
        self.busy = False

    # ---------- Home ----------

    def show_home(self):
        self.clear_screen()

        logo = self.load_image("logo.png", (420, 130), fit=True)
        if logo:
            tk.Label(self.content, image=logo, bg=T["panel"]).pack(pady=(10, 0))
            self.label(self.content, "A single-player gambling simulator. You start with $1,000.",
                       11, fg=T["muted"]).pack(pady=(4, 12))
        else:
            self.title("Welcome to Lucky Lounge",
                       "A single-player gambling simulator. You start with $1,000.")

        games = [
            ("🏎  Car Race", "Bet on one of five colored cars.", self.show_car_race),
            ("🎰  3-Picture Game", "Pull the lever and match pictures.", self.show_picture_game),
            ("🎡  Color Wheel", "Pick red, black, or green and spin.", self.show_color_wheel),
        ]
        for name, description, command in games:
            row = tk.Frame(self.content, bg=T["panel2"])
            row.pack(fill="x", padx=30, pady=6)

            self.button(row, name, lambda c=command: self.goto(c), kind="primary",
                        width=20, pady=10, font=(FONT, 14, "bold")
                        ).pack(side="left", padx=12, pady=10)
            self.label(row, description, 12, bg=T["panel2"]).pack(side="left", padx=10)

        self.label(self.content,
                   "Saving creates a simple .txt file containing your balance.",
                   10, fg=T["muted"]).pack(pady=(14, 6))

    # ---------- Game 1: Car Race ----------

    def show_car_race(self):
        self.clear_screen()
        self.title("🏎 Car Race", "Choose a car and bet on which one finishes first. Win pays 5×.")

        # car picker
        picker = tk.Frame(self.content, bg=T["panel"])
        picker.pack(pady=(0, 10))
        self.car_choice = tk.StringVar(value="Red")

        for name, color in self.cars:
            img = self.load_image(f"{name.lower()}_car.png", (84, 46), fit=True)
            opts = {"image": img, "compound": "top"} if img else {}
            tk.Radiobutton(
                picker, text=name, variable=self.car_choice, value=name,
                indicatoron=False, bd=0, relief="flat", cursor="hand2",
                bg=T["panel2"], fg=T["text"] if img else color,
                selectcolor=T["select"], activebackground="#33405a",
                activeforeground=T["text"],
                font=(FONT, 11, "bold"), padx=12, pady=8,
                command=lambda: self.sound.play("click"), **opts
            ).pack(side="left", padx=5)

        # bet row
        controls = tk.Frame(self.content, bg=T["panel"])
        controls.pack(pady=4)
        bet_frame, self.car_bet_entry = self.bet_controls(controls)
        bet_frame.pack(side="left", padx=(0, 16))
        self.start_btn = self.button(controls, "🏁 START RACE", self.start_race,
                                     kind="primary", padx=18)
        self.start_btn.pack(side="left")

        # track
        self.race_canvas = tk.Canvas(
            self.content, width=self.TRACK_W, height=5 * self.LANE_H + 20,
            bg="#2b2f36", highlightthickness=2, highlightbackground=T["gold"]
        )
        self.race_canvas.pack(pady=14)
        self.draw_track()

        self.race_result = self.label(self.content, "Place your bet to start.", 14, True)
        self.race_result.pack(pady=(0, 6))

        self.racing = False

    def draw_track(self):
        c = self.race_canvas
        c.delete("all")
        self.race_items = {}

        for i, (name, color) in enumerate(self.cars):
            top = 10 + i * self.LANE_H
            c.create_rectangle(0, top, self.TRACK_W, top + self.LANE_H,
                               fill="#33383f" if i % 2 == 0 else "#2b2f36", outline="")
            c.create_line(0, top + self.LANE_H, self.TRACK_W, top + self.LANE_H,
                          fill="#8a8f98", dash=(10, 8))
            c.create_text(14, top + 10, text=name[0], fill=color,
                          font=(FONT, 9, "bold"))

        # checkered finish line
        sq = 10
        for row in range(0, 5 * self.LANE_H + 10, sq):
            for col in range(2):
                if ((row // sq) + col) % 2 == 0:
                    x = self.FINISH_X + 10 + col * sq
                    c.create_rectangle(x, 10 + row, x + sq, 10 + row + sq,
                                       fill="white", outline="")

        for i, (name, color) in enumerate(self.cars):
            top = 10 + i * self.LANE_H
            img = self.load_image(f"{name.lower()}_car.png", (70, 40), fit=True)
            if img:
                w, h = img.width(), img.height()
                y = top + (self.LANE_H - h) / 2
                item = c.create_image(self.START_X, y, image=img, anchor="nw")
                self.race_items[name] = dict(item=item, w=w, h=h, y=y, image=True)
            else:
                w, h = 60, 32
                y = top + (self.LANE_H - h) / 2
                item = c.create_rectangle(self.START_X, y, self.START_X + w, y + h,
                                          fill=color, outline="black", width=2)
                self.race_items[name] = dict(item=item, w=w, h=h, y=y, image=False)

    def move_car(self, name, x):
        car = self.race_items[name]
        if car["image"]:
            self.race_canvas.coords(car["item"], x, car["y"])
        else:
            self.race_canvas.coords(car["item"], x, car["y"], x + car["w"], car["y"] + car["h"])

    def start_race(self):
        if self.busy:
            return
        amount = self.money_amount(self.car_bet_entry)
        if amount is None:
            return

        self.busy = True
        self.race_bet = amount
        self.money -= amount
        self.update_money()
        self.start_btn.config(state="disabled")

        self.race_canvas.delete("trophy")
        self.race_positions = {n: float(self.START_X) for n, _ in self.cars}
        self.race_speeds = {n: random.uniform(4.0, 9.0) for n, _ in self.cars}
        for name in self.race_positions:
            self.move_car(name, self.START_X)

        self.race_result.config(text="🏁 Race in progress...", fg=T["text"])
        self.sound.play("car_engine", loop=True)
        self.race_step()

    def race_step(self):
        for name in self.race_positions:
            self.race_positions[name] += self.race_speeds[name] * random.uniform(0.75, 1.25)
            self.move_car(name, self.race_positions[name])

        finishers = [n for n in self.race_positions
                     if self.race_positions[n] + self.race_items[n]["w"] >= self.FINISH_X]
        if finishers:
            winner = max(finishers, key=lambda n: self.race_positions[n])
            self.finish_race(winner)
        else:
            self.root.after(40, self.race_step)

    def finish_race(self, winner):
        self.sound.stop("car_engine")
        car = self.race_items[winner]
        self.race_canvas.create_text(
            self.race_positions[winner] + car["w"] / 2, car["y"] - 6,
            text="🏆", font=(FONT, 14), tag="trophy"
        )

        chosen = self.car_choice.get()
        if winner == chosen:
            payout = self.race_bet * 5
            self.settle(True, payout, self.race_result,
                        f"🏆 {winner} car won! You won ${payout:,.2f}.")
        else:
            self.settle(False, 0, self.race_result,
                        f"🏁 {winner} car won. Your {chosen} car lost ${self.race_bet:,.2f}.")
        self.start_btn.config(state="normal")

    # ---------- Game 2: Three-picture game ----------

    def show_picture_game(self):
        self.clear_screen()
        self.title("🎰 3-Picture Game", "Pull the lever. Match symbols to win.")

        controls = tk.Frame(self.content, bg=T["panel"])
        controls.pack(pady=5)
        bet_frame, self.picture_bet_entry = self.bet_controls(controls)
        bet_frame.pack(side="left", padx=(0, 16))

        self.lever_button = self.button(controls, "🎰 PULL LEVER", self.pull_lever,
                                        kind="danger", padx=18)
        self.lever_button.pack(side="left")

        machine = tk.Frame(self.content, bg="#0c0f14", bd=0,
                           highlightbackground=T["gold"], highlightthickness=3)
        machine.pack(pady=30)

        self.slot_cells = []
        for _ in range(3):
            cell = tk.Frame(machine, width=130, height=130, bg="#f8f8f8")
            cell.pack(side="left", padx=8, pady=10)
            cell.pack_propagate(False)
            lbl = tk.Label(cell, text="❓", font=(FONT, 56), bg="#f8f8f8")
            lbl.pack(expand=True)
            self.slot_cells.append(lbl)

        self.picture_result = self.label(self.content, "Insert a bet and pull the lever.", 14, True)
        self.picture_result.pack(pady=(0, 6))

        self.label(self.content,
                   f"3 matching = {SLOT_JACKPOT_MULT}×   |   2 matching = bet back"
                   if SLOT_PAIR_MULT == 1 else
                   f"3 matching = {SLOT_JACKPOT_MULT}×   |   2 matching = {SLOT_PAIR_MULT}×",
                   10, fg=T["muted"]).pack(pady=(0, 6))

    def set_symbol(self, label, symbol):
        emoji, filename = symbol
        img = self.load_image(filename, (100, 100), fit=True)
        if img:
            label.config(image=img, text="")
        else:
            label.config(image="", text=emoji)

    def pull_lever(self):
        if self.busy:
            return
        amount = self.money_amount(self.picture_bet_entry)
        if amount is None:
            return

        self.busy = True
        self.slot_bet = amount
        self.money -= amount
        self.update_money()
        self.lever_button.config(state="disabled")
        self.picture_result.config(text="Spinning...", fg=T["text"])

        self.slot_final = [random.choice(self.symbols) for _ in range(3)]
        self.reel_stop = [14, 22, 30]   # frame on which each reel stops
        self.spin_frame = 0
        self.sound.play("slot_spin", loop=True)
        self.spin_step()

    def spin_step(self):
        f = self.spin_frame
        for i, lbl in enumerate(self.slot_cells):
            if f < self.reel_stop[i]:
                self.set_symbol(lbl, random.choice(self.symbols))
            elif f == self.reel_stop[i]:
                self.set_symbol(lbl, self.slot_final[i])
                self.sound.play("click")     # little "clunk" as each reel locks
        self.spin_frame += 1

        if f < max(self.reel_stop):
            self.root.after(70, self.spin_step)
        else:
            self.finish_spin()

    def finish_spin(self):
        self.sound.stop("slot_spin")
        names = [s[0] for s in self.slot_final]
        amount = self.slot_bet

        if names[0] == names[1] == names[2]:
            payout = amount * SLOT_JACKPOT_MULT
            self.settle(True, payout, self.picture_result,
                        f"🎉 JACKPOT! Three {names[0]} symbols! You won ${payout:,.2f}.")
        elif len(set(names)) == 2:
            payout = amount * SLOT_PAIR_MULT
            if payout > amount:
                self.settle(True, payout, self.picture_result,
                            f"Two symbols matched. You won ${payout:,.2f}.")
            else:
                # Pair pays back the stake (or less): not a win, so no win sound.
                self.money += payout
                self.sound.play("click")
                self.picture_result.config(
                    text=(f"Two symbols matched. Your ${amount:,.2f} bet is returned."
                          if payout == amount else
                          f"Two symbols matched. You get back ${payout:,.2f}."),
                    fg=T["text"])
                self.update_money()
                self.busy = False
        else:
            self.settle(False, 0, self.picture_result,
                        f"No match this time. You lost ${amount:,.2f}.")
        self.lever_button.config(state="normal")

    # ---------- Game 3: Color Wheel ----------

    WHEEL_COLORS = ["#c0392b", "#1a1a1a", "#c0392b", "#1a1a1a", "#c0392b", "#1a1a1a", "#1e8449"]
    WHEEL_NAMES = ["Red", "Black", "Red", "Black", "Red", "Black", "Green"]

    def show_color_wheel(self):
        self.clear_screen()
        self.title("🎡 Color Wheel", "Choose a color, place your bet, spin. Red/Black 2×, Green 14×.")

        controls = tk.Frame(self.content, bg=T["panel"])
        controls.pack(pady=5)
        bet_frame, self.color_bet_entry = self.bet_controls(controls)
        bet_frame.pack(side="left", padx=(0, 12))

        self.color_choice = tk.StringVar(value="Red")
        for color, fg in [("Red", "#ff6b5e"), ("Black", "#dddddd"), ("Green", "#4cd37b")]:
            tk.Radiobutton(
                controls, text=color, variable=self.color_choice, value=color,
                indicatoron=False, bd=0, relief="flat", cursor="hand2",
                bg=T["panel2"], fg=fg, selectcolor=T["select"],
                activebackground="#33405a", activeforeground=fg,
                font=(FONT, 11, "bold"), padx=12, pady=6,
                command=lambda: self.sound.play("click")
            ).pack(side="left", padx=3)

        self.spin_button = self.button(controls, "🎡 SPIN", self.spin_color_wheel,
                                       kind="primary", padx=18)
        self.spin_button.pack(side="left", padx=(12, 0))

        self.wheel_canvas = tk.Canvas(self.content, width=360, height=360,
                                      bg=T["panel"], highlightthickness=0)
        self.wheel_canvas.pack(pady=10)

        self.wheel_angle = 0.0
        self.draw_wheel(self.wheel_angle)

        self.wheel_result = self.label(self.content, "Choose a color and place your bet.", 14, True)
        self.wheel_result.pack(pady=(0, 6))

    def draw_wheel(self, rotation=0.0):
        c = self.wheel_canvas
        c.delete("all")
        n = len(self.WHEEL_COLORS)
        extent = 360 / n
        cx, cy, r = 180, 195, 145

        c.create_oval(cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8,
                      fill=T["gold"], outline="")

        for i, color in enumerate(self.WHEEL_COLORS):
            c.create_arc(cx - r, cy - r, cx + r, cy + r,
                         start=i * extent + rotation, extent=extent,
                         fill=color, outline="#ffffff", width=2)
            mid = math.radians(rotation + (i + 0.5) * extent)
            c.create_text(cx + 105 * math.cos(mid), cy - 105 * math.sin(mid),
                          text=self.WHEEL_NAMES[i][0], fill="white",
                          font=(FONT, 16, "bold"))

        c.create_oval(cx - 32, cy - 32, cx + 32, cy + 32,
                      fill="#eeeeee", outline=T["gold"], width=3)
        c.create_text(cx, cy, text="SPIN", font=(FONT, 11, "bold"), fill="#222222")

        # pointer at the top
        c.create_polygon(cx, cy - r + 8, cx - 15, cy - r - 24, cx + 15, cy - r - 24,
                         fill=T["gold"], outline="black", width=2)

    def spin_color_wheel(self):
        if self.busy:
            return
        amount = self.money_amount(self.color_bet_entry)
        if amount is None:
            return

        self.busy = True
        self.wheel_bet = amount
        self.money -= amount
        self.update_money()
        self.spin_button.config(state="disabled")
        self.wheel_result.config(text="The wheel is spinning...", fg=T["text"])

        # decide the outcome, then rotate the wheel so the pointer really lands on it
        self.wheel_outcome = random.choices(["Red", "Black", "Green"], weights=[48, 48, 4])[0]
        slots = [i for i, nme in enumerate(self.WHEEL_NAMES) if nme == self.wheel_outcome]
        idx = random.choice(slots)
        extent = 360 / len(self.WHEEL_COLORS)
        final = (90 - (idx + 0.5) * extent) % 360          # segment centre under the pointer

        self.wheel_from = self.wheel_angle
        self.wheel_final = final
        self.wheel_delta = ((final - self.wheel_angle) % 360) + 360 * random.randint(3, 5)
        self.wheel_step = 0
        self.wheel_steps = 75

        self.sound.play("wheel_spin", loop=True)
        self.animate_wheel()

    def animate_wheel(self):
        if self.wheel_step <= self.wheel_steps:
            t = self.wheel_step / self.wheel_steps
            eased = 1 - (1 - t) ** 3                         # ease-out: slows near the end
            self.wheel_angle = (self.wheel_from + self.wheel_delta * eased) % 360
            self.draw_wheel(self.wheel_angle)
            self.wheel_step += 1
            self.root.after(30, self.animate_wheel)
            return

        self.wheel_angle = self.wheel_final
        self.draw_wheel(self.wheel_angle)
        self.sound.stop("wheel_spin")

        result, amount = self.wheel_outcome, self.wheel_bet
        if result == self.color_choice.get():
            payout = amount * (14 if result == "Green" else 2)
            self.settle(True, payout, self.wheel_result,
                        f"🎉 It landed on {result}! You won ${payout:,.2f}.")
        else:
            self.settle(False, 0, self.wheel_result,
                        f"It landed on {result}. You lost ${amount:,.2f}.")
        self.spin_button.config(state="normal")

    # ---------- Saving / Loading ----------

    def save_game(self):
        filename = filedialog.asksaveasfilename(
            title="Save Game", defaultextension=".txt",
            filetypes=[("Text files", "*.txt")]
        )
        if not filename:
            return
        try:
            with open(filename, "w") as file:
                file.write(f"{self.money:.2f}\n")
            messagebox.showinfo("Saved", "Game balance saved successfully.")
        except OSError as e:
            messagebox.showerror("Save Error", str(e))

    def load_game(self):
        filename = filedialog.askopenfilename(
            title="Load Game", filetypes=[("Text files", "*.txt")]
        )
        if not filename:
            return
        try:
            with open(filename, "r") as file:
                balance = float(file.readline().strip())
            if balance < 0:
                raise ValueError
            self.money = balance
            self.update_money()
            messagebox.showinfo("Loaded", "Game balance loaded successfully.")
        except (OSError, ValueError):
            messagebox.showerror("Load Error",
                                 "The selected file does not contain a valid saved balance.")

    def on_close(self):
        if messagebox.askyesno("Exit", "Are you sure? 67% of gamblers quit right before hitting a jackpot."):
            self.sound.shutdown()
            self.root.destroy()


if __name__ == "__main__":
    # Gives the app its own taskbar icon on Windows (instead of Python's).
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

    root = tk.Tk()
    app = GamblingApp(root)
    root.mainloop()
