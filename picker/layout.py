from typing import NamedTuple

PAGE_ROWS = 6


class Cell(NamedTuple):
    symbol: str
    row: int
    column: int
    span: int


def lay_out(frequent, symbols, columns, span_of):
    cells = []
    row = column = 0
    for symbol in frequent:
        span = min(span_of(symbol), columns)
        if column + span > columns:
            break
        cells.append(Cell(symbol, 0, column, span))
        column += span
    frequent_rows = 1 if cells else 0
    row, column = frequent_rows, 0
    for symbol in symbols:
        span = min(span_of(symbol), columns)
        if column + span > columns:
            row, column = row + 1, 0
        cells.append(Cell(symbol, row, column, span))
        column += span
    return cells, frequent_rows


def move(cells, index, direction):
    if not cells:
        return 0
    if direction == "left":
        return max(index - 1, 0)
    if direction == "right":
        return min(index + 1, len(cells) - 1)
    current = cells[index]
    step = {"up": -1, "down": 1, "pageup": -PAGE_ROWS, "pagedown": PAGE_ROWS}[direction]
    row = max(0, min(current.row + step, cells[-1].row))
    if row == current.row:
        return index

    def distance(other):
        return abs(cells[other].column + cells[other].span / 2
                   - current.column - current.span / 2)

    return min((i for i, cell in enumerate(cells) if cell.row == row), key=distance)
