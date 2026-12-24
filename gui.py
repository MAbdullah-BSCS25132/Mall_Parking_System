
"""
gui.py - Pygame window for Smart Mall Parking System

Features:
    - Parking lot grid
    - Free, reserved and occupied slots
    - Entry and exit gates
    - Mall doors
    - Moving car visualization
    - Simulation speed controls
    - Pause and resume

Controls:
    ESC       Close window
    SPACE     Pause / Resume
    UP        Increase simulation speed
    DOWN      Decrease simulation speed

Run:
    python gui.py
"""

import pygame

from simulation import Simulation
from heatmap import Heatmap

# ---------------------------------------------------------------------------
# Colours (R, G, B)
# ---------------------------------------------------------------------------

BACKGROUND = (24, 26, 32)
LANE = (74, 78, 88)
LANE_ARROW = (150, 156, 170)
LANE_TWO_WAY = (190, 170, 90)
EMPTY = (34, 37, 45)

SLOT_FREE = (72, 170, 96)
SLOT_RESERVED = (232, 190, 60)
SLOT_OCCUPIED = (205, 70, 70)
SLOT_BORDER = (20, 22, 26)

GATE_IN = (70, 130, 220)
GATE_OUT = (170, 100, 210)
MALL = (60, 90, 150)

TEXT = (235, 238, 245)
TEXT_DIM = (150, 156, 170)

# Car colours
CAR_COLOURS = {
    "standard": (90, 170, 255),
    "ev": (60, 215, 200),
    "accessible": (190, 120, 255)
}

CAR_LOST = (255, 140, 60)
CAR_LEAVING = (12, 12, 14)     # a car that is driving to the exit (black)
CAR_LEAVING_EDGE = (215, 218, 228)
HEAT_LOW = (52, 56, 66)             # heatmap colours: one colour, dark -> bright orange
HEAT_HIGH = (255, 150, 30)

PANEL_WIDTH = 270
HEADER_HEIGHT = 44
MAX_CELL = 34

SLOT_COLOURS = {
    "free": SLOT_FREE,
    "reserved": SLOT_RESERVED,
    "occupied": SLOT_OCCUPIED
}


class LotView:
    """Draws the parking lot without modifying the simulation."""

    def __init__(self, lot):
        self.lot = lot

        self.cell = max(14, min(MAX_CELL, 1100 // lot.cols))
        self.origin = (12, HEADER_HEIGHT)

        self.width = (
            self.origin[0] * 2
            + lot.cols * self.cell
            + PANEL_WIDTH
        )

        self.height = max(HEADER_HEIGHT + lot.rows * self.cell + 16, 640)
        self.panel_x = self.origin[0] * 2 + lot.cols * self.cell + 8      # left edge of the right panel
        self.menu_button = pygame.Rect(self.panel_x, HEADER_HEIGHT, PANEL_WIDTH - 24, 38)
        self.heat_button = pygame.Rect(290, 8, 150, 28)            # in the top strip, between title and status
        # control bar under the grid: (name, text, rectangle). Rate buttons are named ("rate", value)
        bar_y = HEADER_HEIGHT + lot.rows * self.cell + 10
        self.controls = []
        x = self.origin[0]
        for name, text, width in [("pause", "Pause (Space)", 124), ("rush", "RUSH HOUR +60 (R)", 170),
                                  (("rate", 0.07), "Quiet", 78), (("rate", 0.16), "Normal", 78),
                                  (("rate", 0.22), "Busy", 78), (("rate", 0.35), "Rush", 78)]:
            self.controls.append((name, text, pygame.Rect(x, bar_y, width, 34)))
            x += width + 8
        self.font_small = pygame.font.SysFont(
            None, max(14, self.cell * 6 // 10)
        )

        self.font_title = pygame.font.SysFont(None, 30)
        self.font_text = pygame.font.SysFont(None, 22)

    def rect(self, cell):
        """Return the pixel rectangle of a grid cell."""

        row, col = cell

        return pygame.Rect(
            self.origin[0] + col * self.cell,
            self.origin[1] + row * self.cell,
            self.cell,
            self.cell
        )

    def center(self, cell):
        """Return the pixel centre of a cell."""

        return self.rect(cell).center

    # ------------------------------------------------------------------
    # Main drawing
    # ------------------------------------------------------------------

    def draw(self, screen):
        screen.fill(BACKGROUND)

        title = self.font_title.render(
            "Smart Mall Parking System", True, TEXT
        )

        screen.blit(title, (self.origin[0], 10))

        for row in range(self.lot.rows):
            for col in range(self.lot.cols):
                self._draw_cell(screen, (row, col))

        doors = self.rect(
            self.lot.mall_doors[0]
        ).unionall([
            self.rect(d) for d in self.lot.mall_doors
        ])

        self._label(screen, "MALL DOORS", doors, TEXT)

        self._draw_legend(screen)

    # ------------------------------------------------------------------
    # Draw individual cells
    # ------------------------------------------------------------------

    def _draw_cell(self, screen, cell):
        lot = self.lot
        rect = self.rect(cell)

        kind = lot.cell_type(cell)

        if kind == "slot":
            info = lot.slots[cell]

            pygame.draw.rect(
                screen,
                SLOT_COLOURS[info["state"]],
                rect.inflate(-2, -2),
                border_radius=4
            )

            if info["type"] != "standard":
                label = "E" if info["type"] == "ev" else "A"
                self._label(screen, label, rect, (20, 22, 26))

        elif kind == "lane":
            pygame.draw.rect(screen, LANE, rect)

            if lot.is_two_way(cell):
                self._draw_two_way_mark(screen, rect)
            else:
                self._draw_arrow(screen, cell, rect)

        elif kind == "entry":
            pygame.draw.rect(screen, GATE_IN, rect)
            self._label(screen, "IN", rect, TEXT)

        elif kind == "exit":
            pygame.draw.rect(screen, GATE_OUT, rect)
            self._label(screen, "OUT", rect, TEXT)

        elif kind == "door":
            pygame.draw.rect(screen, MALL, rect)

        else:
            pygame.draw.rect(screen, EMPTY, rect)

    # ------------------------------------------------------------------
    # Lane markings
    # ------------------------------------------------------------------

    def _draw_arrow(self, screen, cell, rect):
        """Draw an arrow on a one-way lane."""

        direction = self.lot.lane_direction(cell)

        if direction == 0 or cell[1] in self.lot.vertical_cols:
            return

        cx, cy = rect.center
        s = max(3, self.cell // 6)

        points = [
            (cx + direction * s, cy),
            (cx - direction * s, cy - s),
            (cx - direction * s, cy + s)
        ]

        pygame.draw.polygon(screen, LANE_ARROW, points)

    def _draw_two_way_mark(self, screen, rect):
        """Draw markings on two-way lanes."""

        cx = rect.centerx
        q = self.cell // 4

        pygame.draw.line(
            screen,
            LANE_TWO_WAY,
            (cx, rect.top + q // 2),
            (cx, rect.top + q + q // 2),
            2
        )

        pygame.draw.line(
            screen,
            LANE_TWO_WAY,
            (cx, rect.bottom - q - q // 2),
            (cx, rect.bottom - q // 2),
            2
        )

    # ------------------------------------------------------------------
    # Text labels
    # ------------------------------------------------------------------

    def _label(self, screen, text, rect, colour):
        image = self.font_small.render(text, True, colour)
        screen.blit(image, image.get_rect(center=rect.center))

    # ------------------------------------------------------------------
    # Legend
    # ------------------------------------------------------------------

    def _draw_legend(self, screen):
        x = self.panel_x
        y = HEADER_HEIGHT + 284                             # below the Stop button and the dashboard
        screen.blit(self.font_text.render("Legend", True, TEXT), (x, y))
        items = [(SLOT_FREE, "Free slot"), (SLOT_RESERVED, "Reserved slot"),
                 (SLOT_OCCUPIED, "Occupied slot"), (LANE, "One-way lane (arrow)"), (LANE, "Two-way lane (dashes)"),
                 (CAR_COLOURS["standard"], "Car going to a slot"), (CAR_LOST, "Car waiting for a new slot"),
                 (CAR_LEAVING, "Car leaving (black)"), (GATE_IN, "Entry gate"), (GATE_OUT, "Exit gate"), (MALL, "Mall doors")]
        for i, (colour, name) in enumerate(items):
            top = y + 26 + i * 19
            pygame.draw.rect(screen, colour, (x, top, 14, 14), border_radius=3)
            screen.blit(self.font_text.render(name, True, TEXT_DIM), (x + 24, top - 1))
        screen.blit(self.font_text.render("E = EV slot,  A = accessible", True, TEXT_DIM),
                    (x, y + 26 + len(items) * 19 + 4))

    def draw_dashboard(self, screen, sim):
        """Live numbers of the running simulation, in the right panel under the Stop button."""
        names = {"none": "No system", "greedy": "Greedy", "csp": "CSP", "ga": "Genetic"}
        cfg, st = sim.cfg, sim.stats
        allocator = names[cfg["allocator"]] + (" " + cfg["csp_mode"] if cfg["allocator"] == "csp" else "")
        router = {"bfs": "BFS", "ucs": "UCS", "astar": "A*"}[cfg["router"]]
        if cfg["router"] == "astar":
            router += " " + cfg["heuristic"]
        rows = [("Allocator", allocator),
                ("Router", router),
                ("Occupancy", f"{st['occupancy']:.0f} %  ({st['parked']} / {len(sim.lot.slots)})"),
                ("Waiting at gate", str(st["queue_len"])),
                ("Cars driving", str(st["driving"])),
                ("Cars arrived", str(st["cars_arrived"])),
                ("Conflicts", str(st["conflicts"])),
                ("Avg time to park", f"{st['avg_time_to_park']:.1f} ticks"),
                ("Turned away", str(st["turned_away"]))]
        x, y = self.panel_x, HEADER_HEIGHT + 52
        screen.blit(self.font_text.render("Live numbers", True, TEXT), (x, y))
        right = x + PANEL_WIDTH - 24
        for i, (label, value) in enumerate(rows):
            top = y + 26 + i * 21
            screen.blit(self.font_text.render(label, True, TEXT_DIM), (x, top))
            image = self.font_text.render(value, True, TEXT)
            screen.blit(image, (right - image.get_width(), top))

    def _car_body(self, car):
        """Every car is the same size: long in the direction it drives, narrow across.
        On a vertical two-way road it also keeps to its own half (left = up, right = down)."""
        long_side = (self.cell * 3) // 4
        short_side = (self.cell * 2) // 5
        row, col = car.pos
        drow = 0
        if car.path and car.idx + 1 < len(car.path):
            drow = car.path[car.idx + 1][0] - row
        base = self.rect(car.pos)
        if drow != 0:                                   # driving up or down
            body = pygame.Rect(0, 0, short_side, long_side)
            body.center = base.center
            if col in self.lot.vertical_cols:
                body.x += -self.cell // 4 if drow < 0 else self.cell // 4
        else:                                           # driving left or right
            body = pygame.Rect(0, 0, long_side, short_side)
            body.center = base.center
        return body
    
    # ------------------------------------------------------------------
    # Draw moving cars
    # ------------------------------------------------------------------

    def draw_cars(self, screen, cars):
        """Draw every car that is driving in the parking lot."""

        pad = max(3, self.cell // 5)

        for car in cars:

            if car.pos is None or car.state == "parked":
                continue

            if car.state == "leaving":
                colour, edge = CAR_LEAVING, CAR_LEAVING_EDGE       # black car with a light edge
            elif car.state == "lost":
                colour, edge = CAR_LOST, (15, 17, 22)
            else:
                colour, edge = CAR_COLOURS[car.type], (15, 17, 22)
            
            body = self._car_body(car)
            pygame.draw.rect(screen, colour, body, border_radius=5)
            pygame.draw.rect(screen, edge, body, width=2, border_radius=5)


    def draw_menu_button(self, screen, hover):
        """The 'Stop / Menu' button at the top of the right panel."""
        pygame.draw.rect(screen, (95, 155, 240) if hover else GATE_IN, self.menu_button, border_radius=8)
        image = self.font_text.render("STOP / MENU  (Esc)", True, TEXT)
        screen.blit(image, (self.menu_button.centerx - image.get_width() // 2,
                            self.menu_button.centery - image.get_height() // 2))


    def draw_controls(self, screen, sim, paused, mouse):
        """The button bar under the grid: pause, rush hour and the traffic rate."""
        for name, text, rect in self.controls:
            if name == "pause" and paused:
                text = "Resume (Space)"
            chosen = isinstance(name, tuple) and abs(sim.process.rate - name[1]) < 1e-9
            if name == "rush":
                fill = (200, 90, 60)
            elif chosen or (name == "pause" and paused):
                fill = GATE_IN
            else:
                fill = (62, 66, 78) if rect.collidepoint(mouse) else (44, 48, 58)
            pygame.draw.rect(screen, fill, rect, border_radius=8)
            image = self.font_text.render(text, True, TEXT)
            screen.blit(image, (rect.centerx - image.get_width() // 2, rect.centery - image.get_height() // 2))

        HEAT_LOW, HEAT_HIGH = (52, 56, 66), (255, 150, 30)             # one colour, dark -> bright orange

    def _heat_colour(self, v):
        v = max(0.0, min(1.0, v))
        return tuple(int(a + (b - a) * v) for a, b in zip(HEAT_LOW, HEAT_HIGH))
    
    def draw_heat(self, screen, heat, mode):
        """Paint the heatmap over the lot (see-through, so lane arrows stay visible).
        mode: "traffic" (lane cells) or "slots" (parking slots)."""
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        cells = heat.traffic if mode == "traffic" else heat.lot.slots
        for cell in cells:
            if cell in (heat.lot.entry, heat.lot.exit):                 # keep the IN / OUT labels visible
                continue
            colour = self._heat_colour(heat.value(mode, cell))
            pygame.draw.rect(overlay, colour + (215,), self.rect(cell).inflate(-2, -2), border_radius=4)
        screen.blit(overlay, (0, 0))

    def draw_heat_button(self, screen, mode, hover):
        text = {None: "Heat: off (H)", "traffic": "Heat: traffic (H)", "slots": "Heat: slots (H)"}[mode]
        fill = GATE_IN if mode else ((84, 90, 106) if hover else (62, 66, 78))
        pygame.draw.rect(screen, fill, self.heat_button, border_radius=8)
        image = self.font_text.render(text, True, TEXT)
        screen.blit(image, (self.heat_button.centerx - image.get_width() // 2,
                            self.heat_button.centery - image.get_height() // 2))

    def draw_heat_legend(self, screen, mode):
        """Colour bar at the bottom of the right panel."""
        x, y = self.panel_x, self.height - 32
        name = "car traffic" if mode == "traffic" else "slot usage (relative)"
        screen.blit(self.font_text.render("Heatmap: " + name, True, TEXT), (x, y - 20))
        width = PANEL_WIDTH - 24
        for i in range(width):
            pygame.draw.line(screen, self._heat_colour(i / (width - 1)), (x + i, y), (x + i, y + 10))
        screen.blit(self.font_text.render("low", True, TEXT_DIM), (x, y + 12))
        high = self.font_text.render("high", True, TEXT_DIM)
        screen.blit(high, (x + width - high.get_width(), y + 12))
        
    # ------------------------------------------------------------------
    # Simulation status
    # ------------------------------------------------------------------

    def draw_status(self, screen, text):
        """Display simulation status in the top right corner."""

        image = self.font_text.render(text, True, TEXT_DIM)

        screen.blit(
            image,
            (self.width - image.get_width() - 12, 14)
        )


# ==========================================================================
# Run GUI
# ==========================================================================

def run_gui(config=None):
    """Run the simulation in a window. `config` is the dictionary that Simulation takes.
    Returns "menu" when the user pressed Stop / Menu (or Esc), and "quit" when the window was closed."""
    pygame.init()
    sim = Simulation(config)
    view = LotView(sim.lot)
    screen = pygame.display.set_mode((view.width, view.height))
    pygame.display.set_caption("Smart Mall Parking System")
    clock = pygame.time.Clock()

    speeds = [1, 2, 5, 10, 20, 40, 80, 160]        # simulation ticks per second
    speed_index = 3
    paused = False
    accumulator = 0.0
    heat = Heatmap(sim.lot)
    heat_modes = [None, "traffic", "slots"]      # H cycles through these
    heat_index = 0

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if view.menu_button.collidepoint(event.pos):
                    return "menu"
                if view.heat_button.collidepoint(event.pos):
                    heat_index = (heat_index + 1) % len(heat_modes)
                for name, _, rect in view.controls:
                    if rect.collidepoint(event.pos):
                        if name == "pause":
                            paused = not paused
                        elif name == "rush":
                            sim.rush_hour(60)
                        else:
                            sim.set_rate(name[1])
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "menu"
                elif event.key == pygame.K_h:                          # heatmap: off -> traffic -> slots
                    heat_index = (heat_index + 1) % len(heat_modes)
                elif event.key == pygame.K_r:                          # rush hour: 60 cars at the gate
                    sim.rush_hour(60)
                elif event.key == pygame.K_SPACE:                      # pause / resume
                    paused = not paused
                elif event.key == pygame.K_UP:                         # faster
                    speed_index = min(speed_index + 1, len(speeds) - 1)
                elif event.key == pygame.K_DOWN:                       # slower
                    speed_index = max(speed_index - 1, 0)

        dt = clock.tick(30) / 1000.0                                   # seconds since last frame
        if not paused:
            accumulator += speeds[speed_index] * dt
            steps = int(accumulator)
            accumulator -= steps
            for _ in range(min(steps, 200)):
                sim.step()
                heat.update(sim)

        view.draw(screen)
        if heat_modes[heat_index]:
            view.draw_heat(screen, heat, heat_modes[heat_index])
        view.draw_cars(screen, sim.cars)
        view.draw_dashboard(screen, sim)
        status = f"tick {sim.tick}    speed {speeds[speed_index]}/s"
        view.draw_status(screen, status + ("    PAUSED" if paused else ""))
        mouse = pygame.mouse.get_pos()
        view.draw_menu_button(screen, view.menu_button.collidepoint(mouse))
        view.draw_controls(screen, sim, paused, mouse)
        view.draw_heat_button(screen, heat_modes[heat_index], view.heat_button.collidepoint(mouse))
        if heat_modes[heat_index]:
            view.draw_heat_legend(screen, heat_modes[heat_index])
        pygame.display.flip()

if __name__ == "__main__":
    run_gui()
    pygame.quit()