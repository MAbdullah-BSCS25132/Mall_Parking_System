"""
gui.py  -  Pygame window (Member 1's part, started by Member 4)
================================================================
CHUNK 1:  the window and the colour grid of the parking lot.

What you see:
    grey cells with arrows   horizontal one-way lanes (the arrow shows the direction)
    grey cells with a dashed line   vertical two-way lanes
    green slot               free
    yellow slot              reserved (a car is on its way)
    red slot                 occupied (a car is parked)
    "E" / "A" on a slot      EV charging slot / accessible slot
    IN / OUT                 entry gate (bottom left) and exit gate (bottom right)
    MALL DOORS               mall doors (bottom middle)

Run it:      python gui.py            (or:  python main.py --gui)
Close it:    press ESC or close the window.

Next chunks (not in this file yet): cars moving, start menu, dashboard and buttons.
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

PANEL_WIDTH = 270          # space on the right for the dashboard (next chunk)
HEADER_HEIGHT = 44         # space on top for the title
MAX_CELL = 34              # size of one grid cell in pixels (smaller for big lots)


SLOT_COLOURS = {"free": SLOT_FREE, "reserved": SLOT_RESERVED, "occupied": SLOT_OCCUPIED}


class LotView:
    """Draws the lot. It only READS from the Lot, it never changes anything."""

    def __init__(self, lot):
        self.lot = lot
        # big lots (40 slot columns) need smaller cells so the window still fits
        self.cell = max(14, min(MAX_CELL, 1100 // lot.cols))
        self.origin = (12, HEADER_HEIGHT)                   # top-left corner of the grid
        self.width = self.origin[0] * 2 + lot.cols * self.cell + PANEL_WIDTH
        self.height = HEADER_HEIGHT + lot.rows * self.cell + 16
        self.font_small = pygame.font.SysFont(None, max(14, self.cell * 6 // 10))
        self.font_title = pygame.font.SysFont(None, 30)
        self.font_text = pygame.font.SysFont(None, 22)

    def rect(self, cell):
        """Pixel rectangle of a grid cell (row, col)."""
        row, col = cell
        return pygame.Rect(self.origin[0] + col * self.cell,
                           self.origin[1] + row * self.cell, self.cell, self.cell)

    def center(self, cell):
        """Pixel centre of a cell. The cars (next chunk) will be drawn here."""
        return self.rect(cell).center

    # ------------------------------------------------------------------
    def draw(self, screen):
        screen.fill(BACKGROUND)
        title = self.font_title.render("Smart Mall Parking System", True, TEXT)
        screen.blit(title, (self.origin[0], 10))
        for row in range(self.lot.rows):
            for col in range(self.lot.cols):
                self._draw_cell(screen, (row, col))
        doors = self.rect(self.lot.mall_doors[0]).unionall([self.rect(d) for d in self.lot.mall_doors])
        self._label(screen, "MALL DOORS", doors, TEXT)      # one label across the 4 door cells
        self._draw_legend(screen)

    def _draw_cell(self, screen, cell):
        lot = self.lot
        rect = self.rect(cell)
        kind = lot.cell_type(cell)

        if kind == "slot":
            info = lot.slots[cell]
            pygame.draw.rect(screen, SLOT_COLOURS[info["state"]], rect.inflate(-2, -2), border_radius=4)
            if info["type"] != "standard":                  # small letter: E = EV, A = accessible
                self._label(screen, "E" if info["type"] == "ev" else "A", rect, (20, 22, 26))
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
            pygame.draw.rect(screen, MALL, rect)            # the text is written once in draw()
        else:
            pygame.draw.rect(screen, EMPTY, rect)

    def _draw_arrow(self, screen, cell, rect):
        """A small triangle on one-way lane cells. Crossings and gates get no arrow."""
        direction = self.lot.lane_direction(cell)
        if direction == 0 or cell[1] in self.lot.vertical_cols:
            return
        cx, cy = rect.center
        s = max(3, self.cell // 6)
        points = [(cx + direction * s, cy), (cx - direction * s, cy - s), (cx - direction * s, cy + s)]
        pygame.draw.polygon(screen, LANE_ARROW, points)

    def _draw_two_way_mark(self, screen, rect):
        """A dashed vertical line in the middle of a two-way lane cell (like a road marking)."""
        cx = rect.centerx
        q = self.cell // 4
        pygame.draw.line(screen, LANE_TWO_WAY, (cx, rect.top + q // 2), (cx, rect.top + q + q // 2), 2)
        pygame.draw.line(screen, LANE_TWO_WAY, (cx, rect.bottom - q - q // 2), (cx, rect.bottom - q // 2), 2)

    def _label(self, screen, text, rect, colour):
        image = self.font_small.render(text, True, colour)
        screen.blit(image, image.get_rect(center=rect.center))

    def _draw_legend(self, screen):
        x = self.origin[0] * 2 + self.lot.cols * self.cell + 8
        y = HEADER_HEIGHT
        screen.blit(self.font_text.render("Legend", True, TEXT), (x, y))
        items = [(SLOT_FREE, "Free slot"), (SLOT_RESERVED, "Reserved slot"),
                 (SLOT_OCCUPIED, "Occupied slot"), (LANE, "One-way lane (arrow)"), (LANE, "Two-way lane (dashes)"),
                 (GATE_IN, "Entry gate"), (GATE_OUT, "Exit gate"), (MALL, "Mall doors")]
        for i, (colour, name) in enumerate(items):
            top = y + 30 + i * 26
            pygame.draw.rect(screen, colour, (x, top, 18, 18), border_radius=3)
            screen.blit(self.font_text.render(name, True, TEXT_DIM), (x + 28, top + 1))
        screen.blit(self.font_text.render("E = EV slot,  A = accessible", True, TEXT_DIM),
                    (x, y + 30 + len(items) * 26 + 8))


def run_gui(config=None):
    """Open the window. `config` is the same dictionary that Simulation takes."""
    pygame.init()
    sim = Simulation(config)
    view = LotView(sim.lot)
    screen = pygame.display.set_mode((view.width, view.height))
    pygame.display.set_caption("Smart Mall Parking System")
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
        view.draw(screen)
        pygame.display.flip()
        clock.tick(30)                                      # 30 frames per second
    pygame.quit()


if __name__ == "__main__":
    run_gui()