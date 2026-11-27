"""Build small Documents by hand, so a rule can be tested on exactly the layout it handles."""

from invoice2iso.pdftext import Cell, Document, Row


def make_doc(*rows, column_width: float = 160.0) -> Document:
    """Each row is a list of cells; a cell is a string or (text, size, bold). Cells sit in columns."""
    out = []
    for r, row in enumerate(rows):
        cells = []
        for c, cell in enumerate(row):
            text, size, bold = (cell, 9.5, False) if isinstance(cell, str) else cell
            x0 = 50 + c * column_width
            cells.append(Cell(x0, x0 + 5 * len(text), text, size, bold))
        out.append(Row(100 + 14 * r, tuple(cells)))
    return Document(tuple(out))
