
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

        self.height = HEADER_HEIGHT + lot.rows * self.cell + 16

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
        x = (
            self.origin[0] * 2
            + self.lot.cols * self.cell
            + 8
        )

        y = HEADER_HEIGHT

        screen.blit(
            self.font_text.render("Legend", True, TEXT),
            (x, y)
        )

        items = [
            (SLOT_FREE, "Free slot"),
            (SLOT_RESERVED, "Reserved slot"),
            (SLOT_OCCUPIED, "Occupied slot"),
            (LANE, "One-way lane (arrow)"),
            (LANE, "Two-way lane (dashes)"),
            (GATE_IN, "Entry gate"),
            (GATE_OUT, "Exit gate"),
            (CAR_COLOURS["standard"], "Car going to a slot"), (CAR_LOST, "Car waiting for a new slot"),
            (CAR_LEAVING, "Car leaving (black)"),
            (MALL, "Mall doors")
        ]

        for i, (colour, name) in enumerate(items):
            top = y + 30 + i * 26

            pygame.draw.rect(
                screen,
                colour,
                (x, top, 18, 18),
                border_radius=3
            )

            screen.blit(
                self.font_text.render(name, True, TEXT_DIM),
                (x + 28, top + 1)
            )

        screen.blit(
            self.font_text.render(
                "E = EV slot, A = accessible",
                True,
                TEXT_DIM
            ),
            (x, y + 30 + len(items) * 26 + 8)
        )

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
    """Open the window and run the simulation."""

    pygame.init()

    sim = Simulation(config)
    view = LotView(sim.lot)

    screen = pygame.display.set_mode(
        (view.width, view.height)
    )

    pygame.display.set_caption(
        "Smart Mall Parking System"
    )

    clock = pygame.time.Clock()

    speeds = [1, 2, 5, 10, 20, 40, 80, 160]

    speed_index = 3
    paused = False
    accumulator = 0.0

    running = True

    while running:

        # Handle keyboard and window events
        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:
                    running = False

                elif event.key == pygame.K_SPACE:
                    paused = not paused

                elif event.key == pygame.K_UP:
                    speed_index = min(
                        speed_index + 1,
                        len(speeds) - 1
                    )

                elif event.key == pygame.K_DOWN:
                    speed_index = max(
                        speed_index - 1,
                        0
                    )

        # Update simulation
        dt = clock.tick(30) / 1000.0

        if not paused:

            accumulator += speeds[speed_index] * dt

            steps = int(accumulator)
            accumulator -= steps

            for _ in range(min(steps, 200)):
                sim.step()

        # Draw everything
        view.draw(screen)

        view.draw_cars(screen, sim.cars)

        status = (
            f"tick {sim.tick}    "
            f"speed {speeds[speed_index]}/s"
        )

        if paused:
            status += "    PAUSED"

        view.draw_status(screen, status)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    run_gui()
