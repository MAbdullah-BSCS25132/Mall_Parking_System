from collections import deque
ROWS = 14
COLS = 23
ENTRY = (13, 0)
EXIT = (13, 22)
MALL_DOORS = [(13, 9), (13, 10), (13, 11), (13, 12)]
SLOT_TYPES = ['standard', 'ev', 'accessible']
SLOT_STATES = ['free', 'reserved', 'occupied']
ELIGIBLE = {'standard': ['standard'], 'ev': ['ev', 'standard'], 'accessible': ['accessible', 'standard']}
LANE_ROWS = {0: +1, 3: -1, 6: +1, 9: -1, 12: +1}
SLOT_ROWS = {1: 0, 2: 3, 4: 3, 5: 6, 7: 6, 8: 9, 10: 9, 11: 12}
SPECIAL_ROW = 11
DOOR_ROW = 13
ENTRY_LANE_CELL = (12, 0)

class Lot:

    def __init__(self, slot_cols=20):
        self.slot_cols = slot_cols
        self.rows = ROWS
        self.left_col = 0
        group = 5 if slot_cols == 10 else 10
        self.slot_grid_cols = []
        self.aisle_cols = []
        col = 1
        for k in range(slot_cols):
            self.slot_grid_cols.append(col)
            col += 1
            if (k + 1) % group == 0 and k + 1 < slot_cols:
                self.aisle_cols.append(col)
                col += 1
        self.cols = col + 1
        self.right_col = self.cols - 1
        self.vertical_cols = {self.left_col, self.right_col, *self.aisle_cols}
        self.entry = (DOOR_ROW, self.left_col)
        self.exit = (DOOR_ROW, self.right_col)
        middle = self.cols // 2
        self.mall_doors = [(DOOR_ROW, c) for c in range(middle - 2, middle + 2)]
        self.slots = {}
        for row in SLOT_ROWS:
            for col in self.slot_grid_cols:
                self.slots[row, col] = {'type': 'standard', 'state': 'free'}
        n_accessible = slot_cols * 8 // 20
        n_ev_each_side = (slot_cols - n_accessible) // 2
        for position, col in enumerate(self.slot_grid_cols):
            if position < n_ev_each_side or position >= n_ev_each_side + n_accessible:
                self.slots[SPECIAL_ROW, col]['type'] = 'ev'
            else:
                self.slots[SPECIAL_ROW, col]['type'] = 'accessible'

    def in_grid(self, cell):
        row, col = cell
        return 0 <= row < self.rows and 0 <= col < self.cols

    def is_lane(self, cell):
        if not self.in_grid(cell):
            return False
        row, col = cell
        if row == DOOR_ROW:
            return cell == self.entry or cell == self.exit
        if row in LANE_ROWS:
            return True
        if col in self.vertical_cols:
            return True
        return False

    def is_slot(self, cell):
        return cell in self.slots

    def lane_direction(self, cell):
        row, _col = cell
        if row in LANE_ROWS and self.is_lane(cell):
            return LANE_ROWS[row]
        return 0

    def is_two_way(self, cell):
        row, col = cell
        return self.is_lane(cell) and row not in LANE_ROWS and (row != DOOR_ROW) and (col in self.vertical_cols)

    def cell_type(self, cell):
        if cell == self.entry:
            return 'entry'
        if cell == self.exit:
            return 'exit'
        if cell in self.mall_doors:
            return 'door'
        if self.is_slot(cell):
            return 'slot'
        if self.is_lane(cell):
            return 'lane'
        return 'empty'

    def slot_access_cell(self, slot):
        row, col = slot
        return (SLOT_ROWS[row], col)

    def neighbors(self, cell):
        result = []
        if self.is_slot(cell):
            return [(self.slot_access_cell(cell), 1)]
        if cell == self.entry:
            return [(ENTRY_LANE_CELL, 1)]
        if cell == self.exit:
            return []
        if not self.is_lane(cell):
            return []
        row, col = cell
        if row in LANE_ROWS:
            direction = LANE_ROWS[row]
            next_cell = (row, col + direction)
            if self.is_lane(next_cell):
                result.append((next_cell, 1))
        if col in self.vertical_cols:
            for next_row in (row - 1, row + 1):
                next_cell = (next_row, col)
                if next_cell == self.entry:
                    continue
                if self.is_lane(next_cell):
                    result.append((next_cell, 1))
        for next_row in (row - 1, row + 1):
            slot = (next_row, col)
            if self.is_slot(slot) and self.slot_access_cell(slot) == cell:
                result.append((slot, 1))
        return result

    def set_state(self, slot, state):
        if slot not in self.slots:
            raise ValueError(f'{slot} is not a slot')
        if state not in SLOT_STATES:
            raise ValueError(f'bad state {state!r}, use one of {SLOT_STATES}')
        self.slots[slot]['state'] = state

    def free_slots(self, car_type=None):
        if car_type is None:
            allowed_types = SLOT_TYPES
        else:
            allowed_types = ELIGIBLE[car_type]
        result = []
        for slot_type in allowed_types:
            for slot, info in self.slots.items():
                if info['type'] == slot_type and info['state'] == 'free':
                    result.append(slot)
        return result

    def walk_distance(self, slot):
        best = None
        for door in self.mall_doors:
            distance = abs(slot[0] - door[0]) + abs(slot[1] - door[1])
            if best is None or distance < best:
                best = distance
        return best

    def check_reachable(self):
        from_entry = self._reachable_from(self.entry)
        for slot in self.slots:
            if slot not in from_entry:
                return False
        for slot in self.slots:
            if self.exit not in self._reachable_from(slot):
                return False
        return True

    def _reachable_from(self, start):
        seen = {start}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            for next_cell, _cost in self.neighbors(cell):
                if next_cell not in seen:
                    seen.add(next_cell)
                    queue.append(next_cell)
        return seen

    def to_text(self):
        lines = []
        for row in range(self.rows):
            line = ''
            for col in range(self.cols):
                cell = (row, col)
                kind = self.cell_type(cell)
                if kind == 'entry':
                    line += 'I'
                elif kind == 'exit':
                    line += 'O'
                elif kind == 'door':
                    line += 'D'
                elif kind == 'slot':
                    info = self.slots[cell]
                    if info['state'] != 'free':
                        line += '#'
                    elif info['type'] == 'ev':
                        line += 'E'
                    elif info['type'] == 'accessible':
                        line += 'A'
                    else:
                        line += 'S'
                elif kind == 'lane':
                    if row in LANE_ROWS:
                        if col in self.vertical_cols:
                            line += '+'
                        else:
                            line += '>' if LANE_ROWS[row] == +1 else '<'
                    else:
                        line += '|'
                else:
                    line += '.'
            lines.append(f'row {row:2d}  {line}')
        return '\n'.join(lines)
if __name__ == '__main__':
    lot = Lot()
    print(lot.to_text())
    types = [info['type'] for info in lot.slots.values()]
    print('\nTotal slots:', len(lot.slots))
    print('standard:', types.count('standard'), ' ev:', types.count('ev'), ' accessible:', types.count('accessible'))
    print('check_reachable():', lot.check_reachable())
    for size in (10, 20, 40):
        small = Lot(size)
        print(f'Lot({size}) -> {len(small.slots)} slots, {small.cols} columns, vertical lanes at columns {sorted(small.vertical_cols)}, reachable = {small.check_reachable()}')