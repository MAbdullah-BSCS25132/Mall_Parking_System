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

import pygame
from gui import BACKGROUND, GATE_IN, TEXT, TEXT_DIM, LANE, EMPTY, run_gui
from simulation import DEFAULT_CONFIG

# ---------------------------------------------------------------------------
# EDIT THIS: project title and group members  (name, roll number, role)
# ---------------------------------------------------------------------------
PROJECT_TITLE = "Smart Mall Parking System"
PROJECT_SUBTITLE = "Artificial Intelligence - Course Project"
MEMBERS = [
    ("Member 1 name", "Roll no. 1", "GUI and heatmap"),
    ("Member 2 name", "Roll no. 2", "Lot and search (BFS, UCS, A*)"),
    ("Member 3 name", "Roll no. 3", "CSP and Genetic Algorithm"),
    ("Member 4 name", "Roll no. 4", "Simulation, experiments, integration"),
]
SUBMITTED_TO = "Submitted to: Ma'am name"        # set to "" to hide this line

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
    start.center = (middle, HEIGHT - 38)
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
                    return dict(current)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if start.collidepoint(event.pos):
                    return dict(current)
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

        colour = (95, 155, 240) if start.collidepoint(mouse) else GATE_IN
        pygame.draw.rect(screen, colour, start, border_radius=10)
        _text(screen, font_start, "RUN  (Enter)", TEXT, middle, start.y + 14)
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
            choice = show_menu(screen, choice)
            if choice is None:                                     # Esc or window closed in the menu
                break
            if run_gui(choice) == "quit":                          # "menu" -> loop: pick again and re-run
                break
    pygame.quit()


if __name__ == "__main__":
    main()