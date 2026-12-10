# Lucky Lounge — Probability & Gambling Simulator

**Lucky Lounge** is a single-player desktop gambling simulator built with Python and `tkinter`. Designed as an educational tool to demonstrate **probability, odds, expected value (EV), and house edge**, the application gives players a starting virtual balance of **$1,000.00** to test their luck across three animated mini-games with distinct mathematical profiles.

Documentation Confluence: csu-team-yejdl7yi.atlassian.net/wiki/spaces/SD/overview?homepageId=65876

Youtube Video: https://youtu.be/qh_qt3h1NwE


---

## Table of Contents

- [Features](#features)
- [Games & Probability Breakdown](#games--probability-breakdown)
  - [1. Car Race (Fair Game)](#1-car-race-fair-game)
  - [2. 3-Picture Game / Slots (High House Edge)](#2-3-picture-game--slots-high-house-edge)
  - [3. Color Wheel (Weighted Odds)](#3-color-wheel-weighted-odds)
  - [Comparison Summary](#comparison-summary)
- [Installation & Running](#installation--running)
- [Asset-Driven Design](#asset-driven-design)
- [Saving & Loading](#saving--loading)
- [Automated Testing](#automated-testing)
- [Project Structure](#project-structure)

---

## Features

- **Three Animated Mini-Games:** Car Race, 3-Picture Slot Machine, and Color Wheel.
- **Quick-Bet Controls:** Manual bet entry paired with quick chips (`10`, `100`, `1/2`, `2x`, and `Max`).
- **Input Validation:** Prevents negative, zero, non-numeric, or over-balance wagers with clear error dialogs.
- **Round Locking:** Disables navigation and save/load actions while a round is animating (`self.busy`) to prevent state corruption.
- **Audio Manager:** Built-in volume slider (`0`–`100%`) and mute toggle supporting overlapping and looping sound effects via `pygame`.
- **Graceful Fallbacks:** Custom images and sound effects are optional—if assets or optional libraries are missing, the app automatically falls back to emojis, drawn canvas shapes, and silent mode.
- **Save/Load Persistence:** Export and restore your balance using simple `.txt` files.
- **Packaging Ready:** Includes PyInstaller path resolution (`_base_dir()`) and Windows taskbar icon grouping (`APP_ID`).

---

## Games & Probability Breakdown

Each game deducts the wager from the player's balance when a round begins and pays out a **multiplier of the bet (stake included)** upon winning.

### 1. Car Race (Fair Game)

Bet on one of five colored cars (**Red, Blue, Green, Yellow, Purple**) to finish first across a 5-lane track.

- **Mechanics:** At the start of each race, every car is assigned an independent base speed drawn uniformly from $[4.0, 9.0]$. Every $40\text{ ms}$, each car advances by:
  $$\text{step} = \text{base\_speed} \times U(0.75, 1.25)$$
  The first car whose front edge reaches the finish line wins (ties go to the furthest position).
- **Win Probability:** Because all five cars share identical speed distributions, each has an equal chance of winning:
  $$P(\text{win}) = \frac{1}{5} = 0.20 \quad (20\%)$$
- **Payout:** $5\times$ bet.
- **Expected Return (RTP):**
  $$\text{RTP} = 5 \times 0.20 = 1.00 \quad (100\%)$$
- **House Edge:** $0\%$ (mathematically fair over the long run).

---

### 2. 3-Picture Game / Slots (High House Edge)

Pull the lever to spin three independent reels containing five symbols: Cherry (`🍒`), Lemon (`🍋`), Bell (`🔔`), Star (`⭐`), and Seven (`7️⃣`). Reels stop sequentially for suspense.

- **Mechanics:** Each reel selects one of the 5 symbols independently with replacement, yielding $5^3 = 125$ total equally likely outcomes.
- **Configurable Multipliers** (defined at the top of `lucky_lounge.py`):
  - `SLOT_JACKPOT_MULT = 10` (3 matching symbols)
  - `SLOT_PAIR_MULT = 1` (2 matching symbols — stake returned)
- **Outcome Probabilities:**
  - **3-of-a-Kind (Jackpot):** $\frac{5}{125} = 0.04 \ (4\%)$ $\rightarrow$ pays $10\times$
  - **Pair (Exactly 2 Matching):** $\frac{5 \times 4 \times 3}{125} = \frac{60}{125} = 0.48 \ (48\%)$ $\rightarrow$ pays $1\times$ (bet back)
  - **No Match (All Different):** $\frac{5 \times 4 \times 3}{125} = \frac{60}{125} = 0.48 \ (48\%)$ $\rightarrow$ pays $0\times$
- **Expected Return (RTP):**
  $$\text{RTP} = (10 \times 0.04) + (1 \times 0.48) + (0 \times 0.48) = 0.40 + 0.48 = 0.88 \quad (88\%)$$
- **House Edge:** $12\%$.

---

### 3. Color Wheel (Weighted Odds)

Choose **Red**, **Black**, or **Green** and spin the wheel. The animation uses a cubic ease-out curve to decelerate smoothly onto the chosen outcome.

- **Mechanics:** Outcomes are sampled using explicit probability weights (`weights=[48, 48, 4]`), after which the wheel rotates to align a matching segment beneath the top pointer.
- **Probabilities, Payouts, and RTP:**
  - **Red:** $P = 0.48 \ (48\%)$, pays $2\times$ $\rightarrow$ $\text{RTP} = 2 \times 0.48 = 0.96 \ (96\%)$
  - **Black:** $P = 0.48 \ (48\%)$, pays $2\times$ $\rightarrow$ $\text{RTP} = 2 \times 0.48 = 0.96 \ (96\%)$
  - **Green:** $P = 0.04 \ (4\%)$, pays $14\times$ $\rightarrow$ $\text{RTP} = 14 \times 0.04 = 0.56 \ (56\%)$
- **House Edge:** $4\%$ on Red/Black; $44\%$ on Green.

> **Educational Note:** Visually, the wheel displays 7 equal-sized slices (3 Red, 3 Black, 1 Green, or $\approx 42.9\%$, $42.9\%$, $14.3\%$), while the underlying program uses weighted probabilities ($48\%$, $48\%$, $4\%$). This highlights how visual representation in digital games does not always reflect true underlying odds.

---

### Comparison Summary

| Game | Bet Option | Win Probability | Payout Multiplier | Expected Return (RTP) | House Edge |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Car Race** | Any Car | $20\%$ | $5\times$ | $100\%$ | $0\%$ |
| **3-Picture Game** | Spin (Jackpot / Pair) | $4\%$ / $48\%$ | $10\times$ / $1\times$ | $88\%$ | $12\%$ |
| **Color Wheel** | Red or Black | $48\%$ | $2\times$ | $96\%$ | $4\%$ |
| **Color Wheel** | Green | $4\%$ | $14\times$ | $56\%$ | $44\%$ |

---

## Installation & Running

### Requirements
- **Python 3.8+** (with `tkinter`, included in standard Python installations)

### Optional Packages
For enhanced visuals (image scaling, fitted background) and sound effects:

```bash
pip install pillow pygame
```

### Launch the Application

```bash
python lucky_lounge.py
```

---

## Asset-Driven Design

Drop custom files into the `assets/` directory and the application will load them automatically. Any missing file is skipped gracefully without crashing.

```text
assets/
├── sounds/
│   ├── click.wav
│   ├── win.wav
│   ├── lose.wav
│   ├── car_engine.wav
│   ├── slot_spin.wav
│   └── wheel_spin.wav
└── images/
    ├── logo.png
    ├── icon.png
    ├── icon.ico
    ├── background.png
    ├── red_car.png
    ├── blue_car.png
    ├── green_car.png
    ├── yellow_car.png
    ├── purple_car.png
    ├── cherry.png
    ├── lemon.png
    ├── bell.png
    ├── star.png
    └── seven.png
```

---

## Saving & Loading

- **Save (`💾 Save`):** Writes the player's current balance (formatted to 2 decimal places) to a user-selected `.txt` file.
- **Load (`📂 Load`):** Reads the first line of a `.txt` file and validates that it is a non-negative number before updating the balance. Invalid files, negative values, or missing files trigger an error popup and leave the current balance unchanged.

---

## Automated Testing

The project includes a headless `pytest` suite in `test_lucky_lounge.py`. It instantiates `GamblingApp` without launching a GUI window (`GamblingApp.__new__`) and uses lightweight fake stubs (`FakeEntry`, `FakeLabel`, `FakeButton`, `FakeSound`) along with `monkeypatch` so tests run cleanly in any environment without requiring a display or audio device.

### Running the Tests

```bash
pip install pytest
pytest
```

### Test Cases

| ID | Test Function | What It Verifies |
| :--- | :--- | :--- |
| **TC-01** | `test_TC01_validate_bet` | Checks `money_amount()` accepts valid wagers (`50`, `1000`) and rejects invalid inputs (`0`, `-5`, `1001`, `"letters"`, `999999999`) while triggering an error dialog for each. |
| **TC-02** | `test_TC02_calculate_picture_payout` | Checks `finish_spin()` payout calculations and `busy` flag unlock for no match ($0$), pair (`SLOT_PAIR_MULT`), and jackpot (`SLOT_JACKPOT_MULT`). |
| **TC-03** | `test_TC03_save_and_load_balance` | Tests `save_game()` and `load_game()` using `tmp_path` for positive balances (`725.50`), zero balances (`0.0`), negative values (rejected), corrupted text (rejected), and missing files (handled with errors). |

---

## Project Structure

```text
.
├── lucky_lounge.py        # Main application (GUI, game loops, sound manager, save/load)
├── test_lucky_lounge.py   # Pytest unit test suite
├── README.md              # Project documentation
└── assets/                # Optional images and sound effects (auto-discovered)
```
