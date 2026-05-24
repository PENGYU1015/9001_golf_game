"""
golf.py  —  Core classes and game logic for the text-based golf game.

Covers: OOP (Club / Hole / Course / Player / ScoreManager / Game),
        logic/conditionals, and file I/O via JSON.
"""

import json
import os
import random
import sys
import threading
from datetime import datetime

# tty / termios are Unix-only; fall back to numeric input on other platforms
try:
    import tty
    import termios
    _TTY = True
except ImportError:
    _TTY = False


# ── ANSI color constants ──────────────────────────────────────────────────────

class C:
    """ANSI escape codes for terminal colors and styles."""
    RESET  = '\033[0m'
    BOLD   = '\033[1m'
    DIM    = '\033[2m'
    RED    = '\033[91m'
    GREEN  = '\033[92m'
    YELLOW = '\033[93m'
    BLUE   = '\033[94m'
    CYAN   = '\033[96m'
    WHITE  = '\033[97m'


def _color_label(label: str) -> str:
    """Wrap a score label (Birdie, Bogey, …) in the appropriate ANSI color."""
    if 'Albatross' in label or 'ALBATROSS' in label:
        return f'{C.BOLD}{C.CYAN}{label}{C.RESET}'
    if 'Eagle' in label or 'EAGLE' in label:
        return f'{C.BOLD}{C.GREEN}{label}{C.RESET}'
    if 'Birdie' in label:
        return f'{C.GREEN}{label}{C.RESET}'
    if label == 'Par':
        return f'{C.WHITE}{label}{C.RESET}'
    if label == 'Bogey':
        return f'{C.YELLOW}{label}{C.RESET}'
    if 'Double Bogey' in label or label.startswith('+'):
        return f'{C.RED}{label}{C.RESET}'
    return label


# ── Club ─────────────────────────────────────────────────────────────────────

class Club:
    """A golf club with a fixed distance range and accuracy rating."""

    def __init__(self, name: str, min_dist: int, max_dist: int, accuracy: float):
        self.name = name
        self.min_dist = min_dist   # metres at power 1
        self.max_dist = max_dist   # metres at power 10
        self.accuracy = accuracy   # 0.0–1.0; higher → less random spread

    def hit(self, power: int) -> int:
        """
        Simulate one shot. Returns distance in metres.
        power must be an integer 1–10.
        """
        if not (1 <= power <= 10):
            raise ValueError(f"Power must be 1–10, got {power}")
        base = self.min_dist + (self.max_dist - self.min_dist) * (power / 10.0)
        spread = (1.0 - self.accuracy) * 20          # max noise in metres
        noise = random.uniform(-spread, spread)
        return max(1, round(base + noise))

    def __str__(self):
        return f"{self.name:<22} ({self.min_dist}–{self.max_dist} m)"

    def __repr__(self):
        return (f"Club({self.name!r}, min={self.min_dist}, "
                f"max={self.max_dist}, acc={self.accuracy})")


# ── Hole ──────────────────────────────────────────────────────────────────────

class Hole:
    """One hole on a golf course."""

    def __init__(self, number: int, par: int, distance: int,
                 obstacles: list = None):
        self.number = number
        self.par = par
        self.distance = distance          # metres from tee to pin
        self.obstacles = obstacles if obstacles is not None else []

    def has_obstacles(self) -> bool:
        return len(self.obstacles) > 0

    def __str__(self):
        obs = f"  Hazards: {', '.join(self.obstacles)}" if self.obstacles else ""
        return f"Hole {self.number}  |  Par {self.par}  |  {self.distance} m{obs}"


# ── Course ────────────────────────────────────────────────────────────────────

class Course:
    """A golf course made up of multiple holes."""

    def __init__(self, name: str, holes: list):
        self.name = name
        self.holes = holes

    @property
    def total_par(self) -> int:
        return sum(h.par for h in self.holes)

    def __len__(self):
        return len(self.holes)

    def __getitem__(self, index):
        return self.holes[index]

    def __iter__(self):
        return iter(self.holes)


# ── Player ────────────────────────────────────────────────────────────────────

class Player:
    """Tracks a player's name and hole-by-hole stroke scores."""

    _LABELS = {
        -3: "Albatross!",  -2: "Eagle!",  -1: "Birdie!",
         0: "Par",          1: "Bogey",    2: "Double Bogey",
    }

    def __init__(self, name: str):
        self.name = name
        self.scores: list[int] = []   # strokes per completed hole

    # ---------- recording ----------

    def record_hole(self, strokes: int) -> None:
        """Record strokes for one hole. Raises ValueError if strokes < 1."""
        if strokes < 1:
            raise ValueError(f"Strokes must be ≥ 1, got {strokes}")
        self.scores.append(strokes)

    def reset(self) -> None:
        """Clear all recorded scores (start a new round)."""
        self.scores = []

    # ---------- statistics ----------

    @property
    def total_strokes(self) -> int:
        return sum(self.scores)

    def holes_played(self) -> int:
        return len(self.scores)

    def score_vs_par(self, course: 'Course') -> int:
        """Total strokes minus par for the holes already played."""
        played_par = sum(h.par for h in course.holes[:len(self.scores)])
        return self.total_strokes - played_par

    def hole_label(self, hole_index: int, course: 'Course') -> str:
        """Return the score name (Birdie, Bogey, …) for a given hole."""
        if hole_index >= len(self.scores):
            return "Not played"
        diff = self.scores[hole_index] - course.holes[hole_index].par
        if diff <= -3:
            return "Albatross!"
        if diff >= 3:
            return f"+{diff}"
        return self._LABELS[diff]

    def __str__(self):
        return f"Player '{self.name}'  |  {self.total_strokes} strokes"


# ── ScoreManager (File I/O) ───────────────────────────────────────────────────

class ScoreManager:
    """Saves and loads player scores to/from a JSON file."""

    def __init__(self, filepath: str = "scores.json"):
        self.filepath = filepath

    def save_score(self, player: Player, course: Course) -> None:
        """Append this round's result to the scores file."""
        records = self.load_all()
        records.append({
            "player":  player.name,
            "course":  course.name,
            "scores":  player.scores[:],          # copy the list
            "total":   player.total_strokes,
            "par":     course.total_par,
            "vs_par":  player.score_vs_par(course),
            "date":    datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)

    def load_all(self) -> list:
        """Return all records from the file; empty list if file is missing."""
        if not os.path.exists(self.filepath):
            return []
        with open(self.filepath, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return []

    def get_best_scores(self, course_name: str, top_n: int = 5) -> list:
        """Return the top-N records for a course, sorted by score vs par."""
        records = [r for r in self.load_all() if r["course"] == course_name]
        records.sort(key=lambda r: r["vs_par"])
        return records[:top_n]

    def show_leaderboard(self, course_name: str) -> None:
        """Print a formatted leaderboard for a course."""
        best = self.get_best_scores(course_name)
        if not best:
            print("  (No scores on record yet.)")
            return
        print(f"\n  Leaderboard — {course_name}")
        print(f"  {'Rank':<6}{'Player':<16}{'Total':<8}{'vs Par':<10}Date")
        print(f"  {'-'*54}")
        for rank, r in enumerate(best, 1):
            vs = f"+{r['vs_par']}" if r['vs_par'] > 0 else str(r['vs_par'])
            print(f"  {rank:<6}{r['player']:<16}{r['total']:<8}{vs:<10}{r['date']}")


# ── Default course & club set ─────────────────────────────────────────────────

CLUBS = [
    Club("Driver",           180, 260, 0.60),
    Club("3-Wood",           150, 210, 0.65),
    Club("5-Iron",           120, 165, 0.75),
    Club("9-Iron",            80, 125, 0.80),
    Club("Pitching Wedge",    40,  90, 0.85),
    Club("Putter",             1,  20, 0.97),
]


def make_default_course() -> Course:
    """Build a 9-hole course (total par 35)."""
    holes = [
        Hole(1, 4, 320, ["bunker"]),
        Hole(2, 3, 150, []),
        Hole(3, 5, 480, ["water", "trees"]),
        Hole(4, 4, 380, ["bunker"]),
        Hole(5, 3, 175, ["water"]),
        Hole(6, 4, 350, []),
        Hole(7, 5, 510, ["trees"]),
        Hole(8, 3, 140, ["bunker"]),
        Hole(9, 4, 400, ["water"]),
    ]
    return Course("Pine Valley Golf Club", holes)


# ── Game controller ───────────────────────────────────────────────────────────

class Game:
    """Drives the interactive text-based round of golf."""

    PUTTING_RANGE = 20   # metres; within this distance suggest the putter

    def __init__(self, player: Player, course: Course,
                 score_manager: ScoreManager = None):
        self.player = player
        self.course = course
        self.sm = score_manager if score_manager is not None else ScoreManager()

    # ── input helpers ─────────────────────────────────────────────────────────

    def _choose_club(self, remaining: int) -> Club:
        """Prompt the player to pick a club; suggest one based on distance."""
        print()
        for i, club in enumerate(CLUBS, 1):
            tag = " ← recommended" if club.min_dist <= remaining <= club.max_dist else ""
            print(f"    {i}. {club}{tag}")
        while True:
            raw = input("  Choose club (1-6): ").strip()
            if raw.isdigit() and 1 <= int(raw) <= len(CLUBS):
                return CLUBS[int(raw) - 1]
            print("  Enter a number between 1 and 6.")

    def _choose_power(self) -> int:
        """Fallback: prompt for a numeric power value 1–10."""
        while True:
            raw = input("  Power (1-10): ").strip()
            if raw.isdigit() and 1 <= int(raw) <= 10:
                return int(raw)
            print("  Enter a whole number between 1 and 10.")

    def _power_meter(self) -> int:
        """
        Animated swing meter — auto-fills left to right.
        Press any key to lock in the current power level.
        Falls back to numeric input if tty is unavailable.
        """
        if not _TTY:
            return self._choose_power()

        level = [0]
        stop_event = threading.Event()

        def animate():
            for i in range(1, 11):
                if stop_event.is_set():
                    break
                level[0] = i
                # Color shifts green → yellow → red as power increases
                if i <= 3:
                    color = C.GREEN
                elif i <= 6:
                    color = C.YELLOW
                else:
                    color = C.RED
                filled = color + C.BOLD + '█' * i + C.RESET
                empty  = C.DIM + '░' * (10 - i) + C.RESET
                sys.stdout.write(f'\r  Swing! [{filled}{empty}] {i * 10:3d}%  ')
                sys.stdout.flush()
                stop_event.wait(timeout=0.20)   # sleep 0.20s or wake on keypress
            stop_event.set()                    # auto-lock if bar fills completely

        sys.stdout.write('  Press any key to release your swing!\n')
        sys.stdout.flush()

        fd  = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            t = threading.Thread(target=animate, daemon=True)
            t.start()
            sys.stdin.read(1)       # block until any key
            stop_event.set()
            t.join(timeout=0.4)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

        power = max(1, level[0])
        if power <= 3:
            color = C.GREEN
        elif power <= 6:
            color = C.YELLOW
        else:
            color = C.RED
        filled = color + C.BOLD + '█' * power + C.RESET
        empty  = C.DIM + '░' * (10 - power) + C.RESET
        print(f'\r  Swing! [{filled}{empty}] {power * 10:3d}%  '
              f'→ {C.BOLD}Power locked: {power}/10{C.RESET}')
        return power

    @staticmethod
    def _show_distance_bar(hole_dist: int, remaining: int) -> None:
        """
        Print a colored bar showing ball position between tee and pin.

        Traveled portion is green, remaining is dim, ball is bright yellow.
        Example (plain):
          Tee ════════●──────────── Pin
                      ↑ 120m  (200m to go)
        """
        WIDTH     = 38
        remaining = max(0, remaining)
        traveled  = hole_dist - remaining

        ball_col = round(traveled / hole_dist * WIDTH) if hole_dist > 0 else 0
        ball_col = max(0, min(ball_col, WIDTH))

        tee = f'{C.BOLD}Tee{C.RESET}'

        if remaining <= 0:
            bar = C.GREEN + '═' * WIDTH + C.RESET
            pin = C.BOLD + C.YELLOW + ' ★ IN ★' + C.RESET
            print(f'\n  {tee} {bar}{pin}')
        else:
            green_part = (C.GREEN + '═' * ball_col + C.RESET) if ball_col > 0 else ''
            ball       = C.BOLD + C.YELLOW + '●' + C.RESET
            gray_part  = C.DIM + '─' * max(0, WIDTH - ball_col - 1) + C.RESET
            pin        = C.WHITE + ' Pin' + C.RESET
            print(f'\n  {tee} {green_part}{ball}{gray_part}{pin}')
            # Pointer sits under the ball; "Tee " = 4 visible chars + 1 space
            ptr = ' ' * (4 + ball_col)
            print(f'  {ptr}{C.YELLOW}↑{C.RESET} {traveled}m  '
                  f'{C.DIM}({remaining}m to go){C.RESET}')

    # ── one hole ──────────────────────────────────────────────────────────────

    def play_hole(self, hole: Hole) -> int:
        """Play one hole interactively. Returns total strokes taken."""
        par_color = {3: C.CYAN, 4: C.GREEN, 5: C.YELLOW}.get(hole.par, C.WHITE)
        border    = par_color + '┌' + '─' * 56 + '┐' + C.RESET
        side      = par_color + '│' + C.RESET
        bottom    = par_color + '└' + '─' * 56 + '┘' + C.RESET
        print(f'\n{border}')
        print(f'{side}  {C.BOLD}{hole}{C.RESET}')
        print(bottom)

        remaining = hole.distance
        strokes = 0

        while remaining > 0:
            print(f"\n  ▸ Distance to pin: {remaining} m   |   Strokes: {strokes}")
            if remaining <= self.PUTTING_RANGE:
                print("  (Tip: you're very close — consider the Putter!)")

            club  = self._choose_club(remaining)
            power = self._power_meter()
            dist  = club.hit(power)

            # Obstacle hazard: 15 % chance per shot on hazard holes
            penalty = 0
            if hole.obstacles and random.random() < 0.15:
                obs = random.choice(hole.obstacles)
                print(f"  !! Ball lands in {obs}! Penalty stroke added.")
                penalty = 1
                dist = max(1, dist // 2)   # ball barely moves out of hazard

            strokes   += 1 + penalty
            remaining  = max(0, remaining - dist)

            # Show updated ball position on the fairway
            self._show_distance_bar(hole.distance, remaining)

            if remaining <= 0:
                print(f"  >> Shot {dist} m — IN THE HOLE!")
            else:
                print(f"  >> Shot {dist} m  |  {remaining} m to go")

        plain = self._result_label(strokes, hole.par)
        print(f'\n  Result: {_color_label(plain)}')
        return strokes

    @staticmethod
    def _result_label(strokes: int, par: int) -> str:
        names = {-2: "EAGLE!", -1: "Birdie!", 0: "Par",
                  1: "Bogey",   2: "Double Bogey"}
        diff = strokes - par
        if diff <= -3:
            return f"ALBATROSS!! ({strokes} strokes, par {par})"
        if diff >= 3:
            return f"+{diff} ({strokes} strokes, par {par})"
        return f"{names[diff]} ({strokes} strokes, par {par})"

    # ── full round ────────────────────────────────────────────────────────────

    def run(self) -> None:
        W = 56
        top    = C.GREEN + '╔' + '═' * W + '╗' + C.RESET
        mid    = C.GREEN + '║' + C.RESET
        div    = C.GREEN + '╠' + '─' * W + '╣' + C.RESET
        bottom = C.GREEN + '╚' + '═' * W + '╝' + C.RESET

        def row(text: str) -> str:
            visible = len(text.replace(C.RESET,'').replace(C.BOLD,'')
                          .replace(C.GREEN,'').replace(C.YELLOW,'')
                          .replace(C.WHITE,'').replace(C.CYAN,''))
            pad = W - 2 - (len(text) - visible)   # compensate for escape chars
            return f'{mid}  {text}{" " * max(0, pad)}{mid}'

        name_line  = f'{C.BOLD}{C.YELLOW}⛳  {self.course.name}{C.RESET}'
        info_line  = (f'{C.WHITE}{len(self.course)} holes  │  '
                      f'Par {self.course.total_par}  │  '
                      f'Player: {self.player.name}{C.RESET}')
        print(f'\n{top}')
        print(row(name_line))
        print(div)
        print(row(info_line))
        print(bottom)
        input(f'\n  {C.DIM}Press Enter to tee off...{C.RESET}\n')

        for hole in self.course:
            strokes = self.play_hole(hole)
            self.player.record_hole(strokes)

        self._print_scorecard()
        self.sm.save_score(self.player, self.course)
        print(f"\n  Score saved → {self.sm.filepath}")
        print()
        self.sm.show_leaderboard(self.course.name)

    def _print_scorecard(self) -> None:
        top    = C.WHITE + '╔' + '═' * 52 + '╗' + C.RESET
        div    = C.WHITE + '╠' + '─' * 52 + '╣' + C.RESET
        bottom = C.WHITE + '╚' + '═' * 52 + '╝' + C.RESET
        side   = C.WHITE + '║' + C.RESET

        total = self.player.total_strokes
        par   = self.course.total_par
        diff  = total - par
        vs    = f'+{diff}' if diff > 0 else str(diff)

        if diff < 0:
            vs_colored = C.GREEN + C.BOLD + vs + C.RESET
        elif diff == 0:
            vs_colored = C.WHITE + vs + C.RESET
        else:
            vs_colored = C.RED + vs + C.RESET

        print(f'\n{top}')
        print(f'{side}  {C.BOLD}SCORECARD  —  {self.course.name}{C.RESET}')
        print(f'{side}  Player: {C.YELLOW}{self.player.name}{C.RESET}')
        print(div)
        print(f'{side}  {"Hole":>4}  {"Par":>4}  {"Score":>6}  Result')
        print(div)

        for i, hole in enumerate(self.course):
            s     = self.player.scores[i]
            label = self.player.hole_label(i, self.course)
            diff_h = s - hole.par
            score_color = C.GREEN if diff_h < 0 else (C.RED if diff_h > 0 else C.WHITE)
            print(f'{side}  {hole.number:>4}  {hole.par:>4}  '
                  f'{score_color}{s:>6}{C.RESET}  {_color_label(label)}')

        print(div)
        print(f'{side}  {"TOT":>4}  {par:>4}  {total:>6}  ({vs_colored} vs par)')
        print(bottom)
