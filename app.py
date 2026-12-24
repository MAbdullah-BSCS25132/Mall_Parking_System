"""
app.py  -  the front door of the project (Member 4)
====================================================
CHUNK 1 of the app flow:  the TITLE SCREEN.

Flow we are building (one chunk at a time):
    1. Title screen      project name, group members with roll numbers      <- this chunk
    2. Menu screen       choose allocator, router, CSP mode, heuristic ...   (next chunk)
    3. Simulation        the parking lot, with a button to stop
    4. Back to the menu  change the algorithm and run again                  (later chunk)

Run it:      python app.py
Start:       press ENTER or click the button.     Quit: ESC or close the window.
"""

import csv
import os
import threading

import pygame
from gui import BACKGROUND, GATE_IN, TEXT, TEXT_DIM, LANE, EMPTY, run_gui
from simulation import DEFAULT_CONFIG

# ---------------------------------------------------------------------------
# EDIT THIS: project title and group members  (name, roll number, role)
# ---------------------------------------------------------------------------
PROJECT_TITLE = "Smart Mall Parking System"
PROJECT_SUBTITLE = "Artificial Intelligence - Course Project"
MEMBERS = [
    ("Muhammad Abdullah", "BSCS25132", "GUI, heatmap, simulation, experiments"),
    ("Ammara Ashraf", "BSCS25113", "Lot and search (BFS, UCS, A*)"),
    ("Hamayly Naveed", "BSCS25012", "CSP and Genetic Algorithm"),
    ("Muhammad Masoom", "BSCS25142", "Arrivals, metrics and tests"),
]
SUBMITTED_TO = "Submitted to: Ma'am Maria Marrium"

WIDTH, HEIGHT = 1076, 536


def _text(screen, font, text, colour, centre_x, y):
    """Draw text centred horizontally at (centre_x, y)."""
    image = font.render(text, True, colour)
    screen.blit(image, (centre_x - image.get_width() // 2, y))


def show_title(screen):
    """Show the title screen. Returns True when the user wants to start, False to quit."""
    clock = pygame.time.Clock()
    font_big = pygame.font.SysFont(None, 64)
    font_mid = pygame.font.SysFont(None, 30)
    font_row = pygame.font.SysFont(None, 26)
    font_btn = pygame.font.SysFont(None, 30)
    middle = WIDTH // 2
    button = pygame.Rect(0, 0, 240, 52)
    button.center = (middle, HEIGHT - 58)

    while True:
        hover = button.collidepoint(pygame.mouse.get_pos())
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and hover:
                return True

        screen.fill(BACKGROUND)
        _text(screen, font_big, PROJECT_TITLE, TEXT, middle, 40)
        _text(screen, font_mid, PROJECT_SUBTITLE, TEXT_DIM, middle, 100)
        pygame.draw.line(screen, LANE, (middle - 300, 140), (middle + 300, 140), 2)

        # members table: name | roll no | role
        x_name, x_roll, x_role = middle - 330, middle - 30, middle + 90
        y = 160
        for label, x in (("Name", x_name), ("Roll no.", x_roll), ("Part of the project", x_role)):
            screen.blit(font_row.render(label, True, TEXT_DIM), (x, y))
        y += 34
        for name, roll, role in MEMBERS:
            screen.blit(font_row.render(name, True, TEXT), (x_name, y))
            screen.blit(font_row.render(roll, True, TEXT), (x_roll, y))
            screen.blit(font_row.render(role, True, TEXT), (x_role, y))
            y += 34
        if SUBMITTED_TO:
            _text(screen, font_row, SUBMITTED_TO, TEXT_DIM, middle, y + 24)

        colour = (95, 155, 240) if hover else GATE_IN
        pygame.draw.rect(screen, colour, button, border_radius=10)
        _text(screen, font_btn, "START  (Enter)", TEXT, middle, button.y + 15)

        pygame.display.flip()
        clock.tick(30)


# ---------------------------------------------------------------------------
# MENU SCREEN
# Each row: (label, config key, [(button text, value), ...], only-enabled-when function or None)
# ---------------------------------------------------------------------------
MENU_ROWS = [
    ("Slot allocator", "allocator",
     [("No system", "none"), ("Greedy", "greedy"), ("CSP", "csp"), ("Genetic Alg.", "ga")], None),
    ("Route finder", "router",
     [("BFS", "bfs"), ("UCS", "ucs"), ("A*", "astar")], None),
    ("CSP mode", "csp_mode",
     [("Backtracking", "bt"), ("+ MRV", "mrv"), ("+ MRV + FC", "mrv_fc")],
     lambda c: c["allocator"] == "csp"),
    ("A* heuristic", "heuristic",
     [("Manhattan", "manhattan"), ("Euclidean", "euclidean"), ("Zero", "zero")],
     lambda c: c["router"] == "astar"),
    ("Traffic", "rate",
     [("Quiet 0.07", 0.07), ("Normal 0.16", 0.16), ("Busy 0.22", 0.22), ("Rush 0.35", 0.35)], None),
    ("Rogue drivers", "rogue_prob",
     [("0 %", 0.0), ("5 %", 0.05), ("15 %", 0.15)], None),
    ("Lot size", "slot_cols",
     [("80 slots", 10), ("160 slots", 20), ("320 slots", 40)], None),
]
MENU_KEYS = [row[1] for row in MENU_ROWS]


def _menu_buttons():
    """Work out the rectangle of every option button. Returns a list of (row index, value, rect)."""
    buttons = []
    for r, (_, _, options, _) in enumerate(MENU_ROWS):
        y = 84 + r * 52
        for i, (_, value) in enumerate(options):
            buttons.append((r, value, pygame.Rect(260 + i * 172, y, 160, 38)))
    return buttons


def show_menu(screen, choice=None):
    """Show the menu. Returns the chosen settings (a dict for Simulation), or None to quit.
    `choice` lets a later chunk re-open the menu with the previous choices already selected."""
    clock = pygame.time.Clock()
    font_title = pygame.font.SysFont(None, 40)
    font_row = pygame.font.SysFont(None, 26)
    font_btn = pygame.font.SysFont(None, 24)
    font_start = pygame.font.SysFont(None, 30)
    middle = WIDTH // 2
    start = pygame.Rect(0, 0, 260, 50)
    start.center = (middle + 150, HEIGHT - 38)
    experiments = pygame.Rect(0, 0, 260, 50)
    experiments.center = (middle - 150, HEIGHT - 38)
    buttons = _menu_buttons()
    current = {key: DEFAULT_CONFIG[key] for key in MENU_KEYS}
    current.update(choice or {})

    while True:
        mouse = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    return "run", dict(current)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if start.collidepoint(event.pos):
                    return "run", dict(current)
                if experiments.collidepoint(event.pos):
                    return "experiments", dict(current)
                for r, value, rect in buttons:
                    enabled = MENU_ROWS[r][3]
                    if rect.collidepoint(event.pos) and (enabled is None or enabled(current)):
                        current[MENU_ROWS[r][1]] = value

        screen.fill(BACKGROUND)

        screen.blit(font_title.render("Choose the algorithms", True, TEXT), (60, 28))
        for r, (label, key, options, enabled) in enumerate(MENU_ROWS):
            active = enabled is None or enabled(current)
            screen.blit(font_row.render(label, True, TEXT if active else LANE), (60, 92 + r * 52))
        for r, value, rect in buttons:
            label, key, options, enabled = MENU_ROWS[r]
            active = enabled is None or enabled(current)
            text = next(t for t, v in options if v == value)
            if current[key] == value and active:
                fill, ink = GATE_IN, TEXT
            elif active:
                fill, ink = ((62, 66, 78) if rect.collidepoint(mouse) else EMPTY), TEXT_DIM
            else:
                fill, ink = BACKGROUND, LANE
            pygame.draw.rect(screen, fill, rect, border_radius=8)
            pygame.draw.rect(screen, LANE, rect, width=1, border_radius=8)
            image = font_btn.render(text, True, ink)
            screen.blit(image, (rect.centerx - image.get_width() // 2,
                                rect.centery - image.get_height() // 2))

        for rect, name, base in ((start, "RUN  (Enter)", GATE_IN), (experiments, "EXPERIMENTS", (62, 66, 78))):
            colour = (95, 155, 240) if (rect is start and rect.collidepoint(mouse)) else base
            if rect is experiments and rect.collidepoint(mouse):
                colour = (84, 90, 106)
            pygame.draw.rect(screen, colour, rect, border_radius=10)
            _text(screen, font_start, name, TEXT, rect.centerx, rect.y + 14)
        pygame.display.flip()
        clock.tick(30)

# ---------------------------------------------------------------------------
# EXPERIMENTS SCREEN: run the comparisons (30 seeds) and look at the graphs
# ---------------------------------------------------------------------------
SEED_CHOICES = [3, 10, 30]          # 3 = quick test, 30 = the real run for the report


def _clip(font, text, width):
    while font.size(text)[0] > width and len(text) > 4:
        text = text[:-4] + "..."
    return text


def _csv_status(number):
    path = os.path.join("results", f"comparison_{number}.csv")
    if not os.path.exists(path):
        return "not run yet"
    with open(path) as f:
        rows = list(csv.DictReader(f))
    return f"done, {rows[0]['seeds']} seeds" if rows else "not run yet"


def _graph_path(number):
    return os.path.join("results", "graphs", f"comparison_{number}.png")


def view_graph(screen, number, title):
    """Show one saved chart. LEFT / RIGHT or the mouse wheel scroll it. Returns "back" or None (window closed)."""
    image = pygame.image.load(_graph_path(number))
    height = HEIGHT - 90
    image = pygame.transform.smoothscale(image, (int(image.get_width() * height / image.get_height()), height))
    font = pygame.font.SysFont(None, 26)
    font_small = pygame.font.SysFont(None, 22)
    clock = pygame.time.Clock()
    scroll = 0
    most = max(0, image.get_width() - WIDTH)
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    return "back"
                if event.key == pygame.K_RIGHT:
                    scroll = min(most, scroll + 120)
                if event.key == pygame.K_LEFT:
                    scroll = max(0, scroll - 120)
            if event.type == pygame.MOUSEWHEEL:
                scroll = max(0, min(most, scroll - 80 * (event.x or event.y)))
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and event.pos[1] < 40:
                return "back"
        screen.fill((255, 255, 255))
        screen.blit(image, (-scroll, 60))
        pygame.draw.rect(screen, BACKGROUND, (0, 0, WIDTH, 44))
        screen.blit(font.render(f"Comparison {number}: {title}", True, TEXT), (14, 12))
        hint = "Esc = back" + ("     Left / Right or mouse wheel = scroll" if most else "")
        screen.blit(font_small.render(hint, True, TEXT_DIM), (WIDTH - font_small.size(hint)[0] - 14, 14))
        pygame.display.flip()
        clock.tick(30)


def show_experiments(screen):
    """Experiments screen. Returns "back" (to the menu) or None (window closed)."""
    from experiments import COMPARISONS              # imported here so the menu starts fast
    numbers = sorted(COMPARISONS)
    font_title = pygame.font.SysFont(None, 40)
    font_row = pygame.font.SysFont(None, 24)
    font_btn = pygame.font.SysFont(None, 24)
    clock = pygame.time.Clock()
    state = {"running": False, "text": "", "done": 0, "total": 1, "message": "", "stop": False}
    seed_index = len(SEED_CHOICES) - 1

    def work(chosen, n_seeds):
        try:
            import experiments, graphs
            for k, number in enumerate(chosen, 1):
                title, function = experiments.COMPARISONS[number]
                state.update(text=f"Comparison {number}  ({k} of {len(chosen)}):  {title}", done=0, total=n_seeds)

                def on_seed(i, n):
                    state.update(done=i, total=n)
                    if state["stop"]:
                        raise InterruptedError
                rows = experiments.run_comparison(function, list(range(1, n_seeds + 1)), on_seed)
                experiments.save_csv(number, rows, n_seeds)
                graphs.draw(number)
            state["message"] = "Finished. Click Graph to look at a chart."
        except InterruptedError:
            state["message"] = "Stopped."
        except ImportError as error:
            state["message"] = f"Missing package: {error}.  Try: pip install matplotlib"
        except Exception as error:                      # show the problem instead of crashing the window
            state["message"] = f"Error: {error}"
        state["running"] = False

    def start(chosen):
        if not state["running"]:
            state.update(running=True, stop=False, message="", done=0)
            threading.Thread(target=work, args=(chosen, SEED_CHOICES[seed_index]), daemon=True).start()

    rows_y = {number: 92 + i * 32 for i, number in enumerate(numbers)}
    run_btn = {n: pygame.Rect(790, y - 3, 70, 28) for n, y in rows_y.items()}
    graph_btn = {n: pygame.Rect(870, y - 3, 90, 28) for n, y in rows_y.items()}
    seeds_btn = pygame.Rect(40, HEIGHT - 58, 200, 42)
    all_btn = pygame.Rect(260, HEIGHT - 58, 280, 42)
    back_btn = pygame.Rect(WIDTH - 240, HEIGHT - 58, 200, 42)

    def button(rect, text, fill, hover, enabled=True):
        colour = fill if not enabled else ((84, 90, 106) if hover and fill == (62, 66, 78) else (95, 155, 240) if hover and fill == GATE_IN else fill)
        pygame.draw.rect(screen, colour if enabled else BACKGROUND, rect, border_radius=8)
        pygame.draw.rect(screen, LANE, rect, width=1, border_radius=8)
        image = font_btn.render(text, True, TEXT if enabled else LANE)
        screen.blit(image, (rect.centerx - image.get_width() // 2, rect.centery - image.get_height() // 2))

    while True:
        mouse = pygame.mouse.get_pos()
        running = state["running"]
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                state["stop"] = True
                return None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and not running:
                return "back"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if running:
                    if all_btn.collidepoint(pos):
                        state["stop"] = True
                    continue
                if back_btn.collidepoint(pos):
                    return "back"
                if seeds_btn.collidepoint(pos):
                    seed_index = (seed_index + 1) % len(SEED_CHOICES)
                if all_btn.collidepoint(pos):
                    start(numbers)
                for number in numbers:
                    if run_btn[number].collidepoint(pos):
                        start([number])
                    if graph_btn[number].collidepoint(pos) and os.path.exists(_graph_path(number)):
                        if view_graph(screen, number, COMPARISONS[number][0]) is None:
                            return None

        screen.fill(BACKGROUND)
        screen.blit(font_title.render("Experiments", True, TEXT), (40, 24))
        screen.blit(font_row.render("Each comparison runs on seeds 1, 2, 3 ...   Results: CSV in 'results', "
                                    "charts in 'results/graphs'.", True, TEXT_DIM), (40, 58))
        for number in numbers:
            y = rows_y[number]
            screen.blit(font_row.render(str(number), True, TEXT_DIM), (44, y))
            screen.blit(font_row.render(_clip(font_row, COMPARISONS[number][0], 520), True, TEXT), (74, y))
            status = _csv_status(number)
            screen.blit(font_row.render(status, True, TEXT if status.startswith("done") else TEXT_DIM), (610, y))
            button(run_btn[number], "Run", (62, 66, 78), run_btn[number].collidepoint(mouse), not running)
            has_graph = os.path.exists(_graph_path(number))
            button(graph_btn[number], "Graph", (62, 66, 78), graph_btn[number].collidepoint(mouse), has_graph and not running)

        if running:
            screen.blit(font_row.render(_clip(font_row, state["text"], WIDTH - 80), True, TEXT), (40, 392))
            bar = pygame.Rect(40, 420, WIDTH - 80, 16)
            pygame.draw.rect(screen, EMPTY, bar, border_radius=6)
            fill = bar.copy()
            fill.width = int(bar.width * state["done"] / max(1, state["total"]))
            pygame.draw.rect(screen, GATE_IN, fill, border_radius=6)
            screen.blit(font_row.render(f"seed {state['done']} / {state['total']}", True, TEXT_DIM), (40, 442))
        elif state["message"]:
            screen.blit(font_row.render(_clip(font_row, state["message"], WIDTH - 80), True, TEXT), (40, 400))

        button(seeds_btn, f"Seeds: {SEED_CHOICES[seed_index]}", (62, 66, 78), seeds_btn.collidepoint(mouse), not running)
        if running:
            button(all_btn, "STOP", (200, 90, 60), all_btn.collidepoint(mouse))
        else:
            button(all_btn, "RUN ALL COMPARISONS", GATE_IN, all_btn.collidepoint(mouse))
        button(back_btn, "Back  (Esc)", (62, 66, 78), back_btn.collidepoint(mouse), not running)
        pygame.display.flip()
        clock.tick(30)

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(PROJECT_TITLE)
    if show_title(screen):
        choice = None
        while True:
            screen = pygame.display.set_mode((WIDTH, HEIGHT))      # the simulation window has its own size
            picked = show_menu(screen, choice)
            if picked is None:                                     # Esc or window closed in the menu
                break
            action, choice = picked
            if action == "experiments":
                if show_experiments(screen) is None:               # window closed
                    break
                continue                                           # back to the menu, choices kept
            if run_gui(choice) == "quit":                          # "menu" -> loop: pick again and re-run
                break
    pygame.quit()


if __name__ == "__main__":
    main()