# Text-Based Golf Game

A terminal golf game written in Python using only the standard library.  
Play a 9-hole round, avoid hazards, and compete for the best score on the leaderboard.

---

## Project Structure

```
golf_game/
├── golf.py        # Core classes and game logic
├── main.py        # Entry point
├── test_golf.py   # Unit tests (41 test cases)
├── scores.json    # Saved scores — created automatically on first run
└── README.md
```

---

## How to Run

**Play the game:**
```bash
python3 main.py
```

**Run unit tests:**
```bash
python3 -m unittest test_golf -v
```

Requires Python 3.10+ (uses `list[int]` type hints). No third-party packages needed.

---

## Gameplay

Each hole shows the distance to the pin and any hazards present.  
On every shot you:

1. **Choose a club** (1–6) — each club has a different distance range and accuracy
2. **Time your swing** — a power bar fills automatically left to right; press any key to lock in your power at the right moment

Repeat until the ball reaches the hole, then move to the next one.  
A 15 % hazard penalty can add an extra stroke and halve your shot distance.

### Swing Meter

```
Swing! [████████░░]  80%  → Power locked: 8/10
```

The bar color shifts as power increases:

| Power | Color  | Risk   |
|-------|--------|--------|
| 1–3   | Green  | Safe   |
| 4–6   | Yellow | Medium |
| 7–10  | Red    | Max    |

> On systems without Unix terminal support the game falls back to numeric input.

### Distance Bar

After every shot a colored bar shows the ball's current position on the fairway:

```
Tee ════════●─────────────── Pin
            ↑ 120m  (200m to go)
```

| Symbol | Meaning |
|--------|---------|
| `═` (green) | Distance already traveled |
| `●` (yellow) | Ball's current position |
| `─` (dim) | Remaining distance |
| `★ IN ★` | Ball in the hole |

### Clubs

| # | Club           | Range      | Accuracy |
|---|----------------|------------|----------|
| 1 | Driver         | 180–260 m  | 60 %     |
| 2 | 3-Wood         | 150–210 m  | 65 %     |
| 3 | 5-Iron         | 120–165 m  | 75 %     |
| 4 | 9-Iron         | 80–125 m   | 80 %     |
| 5 | Pitching Wedge | 40–90 m    | 85 %     |
| 6 | Putter         | 1–20 m     | 97 %     |

The game highlights a **recommended** club based on the remaining distance.  
When you are within 20 m of the pin, it also suggests switching to the Putter.

### Scoring

| Name          | Score vs par  | Color  |
|---------------|---------------|--------|
| Albatross     | −3 or better  | Cyan   |
| Eagle         | −2            | Green  |
| Birdie        | −1            | Green  |
| Par           | 0             | White  |
| Bogey         | +1            | Yellow |
| Double Bogey+ | +2 or worse   | Red    |

---

## Course — Pine Valley Golf Club

Hole borders are color-coded by par (cyan = par 3, green = par 4, yellow = par 5).

| Hole | Par | Distance | Hazards       |
|------|-----|----------|---------------|
| 1    | 4   | 320 m    | Bunker        |
| 2    | 3   | 150 m    | —             |
| 3    | 5   | 480 m    | Water, Trees  |
| 4    | 4   | 380 m    | Bunker        |
| 5    | 3   | 175 m    | Water         |
| 6    | 4   | 350 m    | —             |
| 7    | 5   | 510 m    | Trees         |
| 8    | 3   | 140 m    | Bunker        |
| 9    | 4   | 400 m    | Water         |
| **Total** | **35** | | |

---

## Code Design

### Classes (`golf.py`)

| Class | Responsibility |
|-------|---------------|
| `Club` | Stores club attributes; `hit(power)` calculates shot distance with controlled randomness |
| `Hole` | Stores hole number, par, distance, and obstacle list |
| `Course` | Container for a list of holes; exposes `total_par` |
| `Player` | Records hole-by-hole scores; computes totals and score labels |
| `ScoreManager` | Saves and loads all-time scores as JSON; provides sorted leaderboard |
| `Game` | Drives the interactive loop — prompts for input, plays each hole, prints the scorecard |

### Helper (`C` class + `_color_label`)

`C` holds ANSI escape code constants (colors, bold, dim, reset).  
`_color_label(label)` wraps any score name in its appropriate color — keeping data methods free of display logic so tests remain unaffected.

### File I/O (`ScoreManager`)

Scores are persisted to `scores.json` after every round.  
The file is created on first run and updated (not overwritten) on each subsequent run.  
`get_best_scores()` filters by course name and sorts by score vs par.

---

## Tests (`test_golf.py`)

41 unit tests across 6 test classes:

| Test class | What it covers |
|---|---|
| `TestClub` | `hit()` range, scaling, invalid input |
| `TestHole` | Obstacle flag, string output |
| `TestCourse` | Total par, length, indexing, iteration |
| `TestPlayer` | Recording scores, vs-par calculation, score labels, reset |
| `TestScoreManager` | Save/load round-trip, multi-record accumulation, sort order, course filter, corrupted file |
| `TestGameHelpers` | `_result_label()` for all score names |

```
Ran 41 tests in 0.003s — OK
```
