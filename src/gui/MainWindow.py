import time
import numpy as np

from PySide6.QtCore import Qt, QRectF, Signal, QTimer, QThread
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QFont
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QComboBox,
    QProgressBar, QButtonGroup, QVBoxLayout, QHBoxLayout, QGridLayout,
    QSlider,
)

from src.csp.sudoku_csp import CSP
from src.csp.ac import arc_consistency
from src.csp.solver import solve, is_valid_clue, is_solvable, generate_board, Level

# normal cell
CELL_COLOR = "#10163a"
# same row / column / 3x3 square as the selected cell
RELATED_COLOR = "#1d2657"
# the selected cell
SELECTED_COLOR = "#4338ca"
# the cell the AI is working on
WORKING_COLOR = "#d97706"
# lines between cells
THIN_LINE_COLOR = "#2b3470"
# lines between 3x3 boxes
THICK_LINE_COLOR = "#8b5cf6"
# numbers that belong to the puzzle
ORIGINAL_DIGIT_COLOR = "#f1f5ff"
# numbers typed by the user
USER_DIGIT_COLOR = "#93c5fd"
CORRECT_DIGIT_COLOR = "#22c55e"
WRONG_DIGIT_COLOR = "#ef4444"

STYLE_SHEET = """
QWidget {
    color: #e5e9ff;
    font-family: "Segoe UI", "Helvetica Neue", Arial;
    font-size: 14px;
}
QWidget#window { background-color: #0b1026; }

QFrame#card {
    background-color: #141a3a;
    border: 1px solid #262e5c;
    border-radius: 18px;
}
QLabel { background: transparent; }
QLabel#title { font-size: 36px; font-weight: bold; color: #ffffff; }
QLabel#subtitle { color: #9aa5d6; font-size: 14px; }
QLabel#cardTitle { font-size: 16px; font-weight: bold; color: #a78bfa; }
QLabel#waiting { font-size: 15px; font-weight: bold; color: #60a5fa; }
QLabel#info {
    background-color: #0f1533;
    border-radius: 10px;
    padding: 7px 10px;
}
QLabel#status {
    background-color: #141a3a;
    border: 1px solid #262e5c;
    border-radius: 12px;
    padding: 10px 14px;
    color: #c4cbf0;
}

QPushButton {
    background-color: #1e2650;
    border: 1px solid #323c75;
    border-radius: 12px;
    padding: 10px 16px;
    font-weight: bold;
}
QPushButton:hover { background-color: #2a3470; }
QPushButton:disabled { color: #5a6391; background-color: #161c40; }
QPushButton:checked {
    border: none;
    background-color: #4f6df5;
}


QComboBox {
    background-color: #1e2650;
    border: 1px solid #323c75;
    border-radius: 10px;
    padding: 8px 12px;
}
QComboBox QAbstractItemView {
    background-color: #1e2650;
    selection-background-color: #6d4fe0;
    border: 1px solid #323c75;
    outline: 0;
}

QProgressBar {
    background-color: #1e2650;
    border: none;
    border-radius: 8px;
    min-height: 16px;
    text-align: center;
    color: white;
}
QProgressBar::chunk {
    border-radius: 8px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3b82f6, stop:1 #8b5cf6);
}

QSlider::groove:horizontal {
    height: 6px;
    background: #1e2650;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #6d4fe0;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #a78bfa;
    width: 16px;
    margin: -6px 0;
    border-radius: 8px;
}
"""

class SudokuBoard(QWidget):
    # A "signal" lets the board send a text message to the main window.
    message = Signal(str)

    def __init__(self):
        super().__init__()

        self.numbers = np.zeros((9, 9), dtype=np.int64)
        self.is_original = [[False] * 9 for _ in range(9)]

        self.selected_row = 0
        self.selected_col = 0

        self.working_cell = None

        self.solution = None
        self.marks = {}

        # The cells typed by the user, in the order they were typed
        self.entry_order = []

        # False: original numbers can not be edited.
        # True : typed numbers will be considered original numbers.
        self.entering_puzzle = False

        # True: the board does not accept any input.
        self.locked = True

        self.setMinimumSize(450, 450)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def load_puzzle(self, puzzle):
        for row in range(9):
            for col in range(9):
                self.numbers[row][col] = puzzle[row][col]
                self.is_original[row][col] = puzzle[row][col] != 0
        self.solution = None
        self.marks = {}
        self.entry_order = []
        self.update()

    def show_solution(self, solution):
        for row in range(9):
            for col in range(9):
                self.numbers[row][col] = solution[row][col]
        self.update()

    def set_working_cell(self, cell):
        self.working_cell = cell
        self.update()

    def get_numbers(self):
        return self.numbers.copy()

    def get_original_numbers(self):
        original = np.zeros((9, 9), dtype=np.int64)
        for row in range(9):
            for col in range(9):
                if self.is_original[row][col]:
                    original[row][col] = self.numbers[row][col]
        return original

    def clear_board(self):
        self.numbers = np.zeros((9, 9), dtype=np.int64)
        self.is_original = [[False] * 9 for _ in range(9)]
        self.solution = None
        self.marks = {}
        self.entry_order = []
        self.update()

    def reset_user_numbers(self):
        for row in range(9):
            for col in range(9):
                if not self.is_original[row][col]:
                    self.numbers[row][col] = 0
        self.marks = {}
        self.entry_order = []
        self.update()

    def get_board_geometry(self):
        # margin for the border is 6 px
        size = min(self.width(), self.height()) - 6
        cell_size = size / 9
        left = (self.width() - size) / 2
        top = (self.height() - size) / 2
        return left, top, cell_size

    def get_cell_color(self, row, col):
        if self.working_cell == (row, col):
            return QColor(WORKING_COLOR)

        if row == self.selected_row and col == self.selected_col:
            return QColor(SELECTED_COLOR)

        same_row = row == self.selected_row
        same_col = col == self.selected_col
        same_box = (row // 3 == self.selected_row // 3 and
                    col // 3 == self.selected_col // 3)
        if same_row or same_col or same_box:
            return QColor(RELATED_COLOR)

        return QColor(CELL_COLOR)

    def paintEvent(self, event):
        # This method is called automatically when the board is updated.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        left, top, cell = self.get_board_geometry()
        board_rect = QRectF(left, top, cell * 9, cell * 9)

        # Everything we draw next will follow this rounded path
        clip_path = QPainterPath()
        clip_path.addRoundedRect(board_rect, 14, 14)
        painter.setClipPath(clip_path)

        # Digits layout
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(int(cell * 0.5))
        painter.setFont(font)

        # Draw the puzzle cells
        for row in range(9):
            for col in range(9):
                cell_rect = QRectF(left + col * cell, top + row * cell, cell, cell)
                painter.fillRect(cell_rect, self.get_cell_color(row, col))

                value = self.numbers[row][col]
                if value != 0:
                    if self.is_original[row][col]:
                        painter.setPen(QColor(ORIGINAL_DIGIT_COLOR))
                    elif (row, col) in self.marks:
                        if self.marks[(row, col)]:
                            painter.setPen(QColor(CORRECT_DIGIT_COLOR))
                        else:
                            painter.setPen(QColor(WRONG_DIGIT_COLOR))
                    else:
                        painter.setPen(QColor(USER_DIGIT_COLOR))
                    painter.drawText(cell_rect, Qt.AlignmentFlag.AlignCenter, str(value))

        # Draw the grid lines
        for i in range(10):
            if i % 3 == 0:
                painter.setPen(QPen(QColor(THICK_LINE_COLOR), 3))
            else:
                painter.setPen(QPen(QColor(THIN_LINE_COLOR), 1))
            x = left + i * cell
            y = top + i * cell
            # vertical line
            painter.drawLine(int(x), int(top), int(x), int(top + cell * 9))
            # horizontal line
            painter.drawLine(int(left), int(y), int(left + cell * 9), int(y))

        # Draw the rounded outer border
        painter.setClipping(False)
        painter.setPen(QPen(QColor(THICK_LINE_COLOR), 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(board_rect, 14, 14)

    def mousePressEvent(self, event):
        # Convert the mouse position into a row and a column
        left, top, cell = self.get_board_geometry()
        col = int((event.position().x() - left) // cell)
        row = int((event.position().y() - top) // cell)

        if 0 <= row < 9 and 0 <= col < 9:
            self.selected_row = row
            self.selected_col = col
            self.update()
        self.setFocus()

    def keyPressEvent(self, event):
        key = event.key()
        text = event.text()

        # Arrow keys move the selected cell
        if key == Qt.Key.Key_Up:
            self.selected_row = max(0, self.selected_row - 1)
        elif key == Qt.Key.Key_Down:
            self.selected_row = min(8, self.selected_row + 1)
        elif key == Qt.Key.Key_Left:
            self.selected_col = max(0, self.selected_col - 1)
        elif key == Qt.Key.Key_Right:
            self.selected_col = min(8, self.selected_col + 1)

        # Digits 1-9 write a number into the selected cell
        elif text != "" and text in "123456789":
            self.set_selected_cell(int(text))

        # Delete / Backspace / 0 remove the number
        elif key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) or text == "0":
            self.set_selected_cell(0)

        else:
            # ignore all other keys and send it to the widget
            super().keyPressEvent(event)

        self.update()

    def is_grid_solvable(self, grid):
        # True if the grid has no conflicts and can still be solved
        csp = CSP(grid.copy())
        return is_valid_clue(csp) and is_solvable(csp)

    def check_user_numbers(self):
        # Colors every user-typed number: green = fine, red = makes the puzzle unsolvable.
        self.marks = {}

        # Keep only the cells that still hold a user-typed number
        cells = [(r, c) for (r, c) in self.entry_order
                 if self.numbers[r][c] != 0 and not self.is_original[r][c]]
        self.entry_order = cells

        if not cells:
            self.update()
            return

        # Original puzzle + all user numbers
        grid = self.get_original_numbers()
        all_grid = grid.copy()
        for row, col in cells:
            all_grid[row][col] = self.numbers[row][col]

        # Fast path: everything together is solvable, so every number is green
        if self.is_grid_solvable(all_grid):
            for cell in cells:
                self.marks[cell] = True
            self.update()
            return

        # Otherwise add the numbers one by one, in the order they were typed.
        # A number that makes the puzzle unsolvable is red and is NOT kept,
        # so it does not turn the later numbers red too.
        for row, col in cells:
            grid[row][col] = self.numbers[row][col]
            if self.is_grid_solvable(grid):
                self.marks[(row, col)] = True
            else:
                self.marks[(row, col)] = False
                grid[row][col] = 0

        self.update()

    def set_selected_cell(self, value):
        row = self.selected_row
        col = self.selected_col

        if self.locked:
            self.message.emit("The board is locked. Generate a puzzle and click Solve Manual first.")
            return

        if self.is_original[row][col] and not self.entering_puzzle:
            self.message.emit("This number is an original number related to the puzzle.")
            return

        self.numbers[row][col] = value
        self.is_original[row][col] = self.entering_puzzle and value != 0

        if not self.entering_puzzle:
            # remember the typing order (newest number at the end)
            if (row, col) in self.entry_order:
                self.entry_order.remove((row, col))
            if value != 0:
                self.entry_order.append((row, col))
            self.check_user_numbers()

        self.update()


class TaskThread(QThread):
    """Runs one function in the background.
    When it ends, QThread's own `finished` signal is emitted and the
    result (or the error text) can be read from the thread object.
    The function must NOT touch any widget."""

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self.func = func
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.func()
        except Exception as error:
            self.error = str(error)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("window")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle("Sudoku AI")
        self.resize(1280, 780)
        self.setMinimumSize(1200, 700)
        self.setStyleSheet(STYLE_SHEET)

        self.mode = None   # "play" or "custom"

        self.ac3_steps = []
        self.ac3_index = -1
        self.ac3_base = None
        self.final_solution = None
        self.ac3_timer = QTimer(self)
        self.ac3_timer.setInterval(400)
        self.ac3_timer.timeout.connect(self.on_ac3_timer)

        self.task = None               # the background thread that is running now
        self.solving_enabled = False   # remembers the state of the solve buttons
        self.locked_before_task = True

        # Create the main pieces
        self.board = SudokuBoard()
        self.board.message.connect(self.set_status)

        self.status_label = QLabel()
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)

        header = self.create_header()
        controls_section = self.create_controls_section()
        ac3_section = self.create_ac3_section()

        board_card = QFrame()
        board_card.setObjectName("card")
        board_layout = QVBoxLayout(board_card)
        board_layout.setContentsMargins(16, 16, 16, 16)
        board_layout.addWidget(self.board)

        # Left column: board + status
        left_column = QVBoxLayout()
        left_column.setSpacing(14)
        left_column.addWidget(board_card, 1)
        left_column.addWidget(self.status_label)

        # Middle column: controls
        middle_column = QVBoxLayout()
        middle_column.addWidget(controls_section)
        middle_column.addStretch()

        # Body = board | controls | AC-3 panel
        body = QHBoxLayout()
        body.setSpacing(20)
        body.addLayout(left_column, 1)
        body.addLayout(middle_column)
        body.addWidget(ac3_section)

        # Whole window = header + body
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 22, 28, 24)
        main_layout.setSpacing(18)
        main_layout.addLayout(header)
        main_layout.addLayout(body, 1)

        self.set_mode("play")
        self.board.setFocus()

    def make_button(self, text, on_click, primary=False):
        button = QPushButton(text)
        if primary:
            button.setObjectName("primary")

        # keeps keyboard focus away from the buttons
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(on_click)
        return button

    def create_header(self):
        title = QLabel("Sudoku AI")
        title.setObjectName("title")
        subtitle = QLabel("Solve sudoku or let the AI solve it for you")
        subtitle.setObjectName("subtitle")

        title_layout = QVBoxLayout()
        title_layout.setSpacing(0)
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        self.play_mode_button = self.make_button("Play with AI", lambda: self.set_mode("play"))
        self.custom_mode_button = self.make_button("Custom Sudoku", lambda: self.set_mode("custom"))

        # Checkable buttons in one group
        self.mode_group = QButtonGroup(self)
        for button in (self.play_mode_button, self.custom_mode_button):
            button.setCheckable(True)
            self.mode_group.addButton(button)

        header = QHBoxLayout()
        header.addLayout(title_layout)
        header.addStretch()
        header.addWidget(self.play_mode_button)
        header.addWidget(self.custom_mode_button)
        return header

    def create_controls_section(self):
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(290)

        title = QLabel("Controls")
        title.setObjectName("cardTitle")

        # Action buttons
        self.generate_button = self.make_button("Generate Puzzle", self.on_generate_clicked, primary=True)
        self.solve_manual_button = self.make_button("Solve Manual", self.on_solve_manual_clicked, primary=True)
        self.solve_ai_button = self.make_button("Solve with AI", self.on_solve_ai_clicked, primary=True)
        self.solve_now_button = self.make_button("Solve Instantly", self.on_solve_now_clicked, primary=True)
        self.validate_button = self.make_button("Validate Puzzle", self.on_validate_clicked)
        self.clear_button = self.make_button("Clear Board", self.on_clear_clicked)
        self.reset_button = self.make_button("Reset", self.on_reset_clicked)

        self.level_combo = QComboBox()
        self.level_combo.addItem("Easy", Level.EASY)
        self.level_combo.addItem("Medium", Level.MEDIUM)
        self.level_combo.addItem("Hard", Level.HARD)
        self.level_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(self.level_combo)
        layout.addWidget(self.generate_button)
        layout.addWidget(self.validate_button)
        layout.addWidget(self.solve_manual_button)
        layout.addWidget(self.solve_ai_button)
        layout.addWidget(self.solve_now_button)
        layout.addWidget(self.clear_button)
        layout.addWidget(self.reset_button)
        return card

    def create_ac3_section(self):
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(340)

        title = QLabel("AC-3 Visualization")
        title.setObjectName("cardTitle")

        self.ac3_status_label = QLabel()
        self.ac3_status_label.setObjectName("waiting")

        # One label per piece of information
        self.current_cell_label = QLabel()
        self.current_domain_label = QLabel()
        self.removed_values_label = QLabel()
        self.before_domain_label = QLabel()
        self.after_domain_label = QLabel()
        self.solve_time_label = QLabel()
        for label in (self.current_cell_label, self.current_domain_label,
                      self.removed_values_label, self.before_domain_label,
                      self.after_domain_label, self.solve_time_label):
            label.setObjectName("info")

        self.speed_label = QLabel("Speed: 7")
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(7)
        self.speed_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.speed_slider.valueChanged.connect(self.on_speed_changed)
        speed_layout = QHBoxLayout()
        speed_layout.setSpacing(10)
        speed_layout.addWidget(self.speed_label)
        speed_layout.addWidget(self.speed_slider, 1)

        # Playback buttons in a 2x2 grid
        self.previous_step_button = self.make_button("Previous Step", self.on_previous_clicked)
        self.next_step_button = self.make_button("Next Step", self.on_next_clicked)
        self.play_button = self.make_button("Play", self.on_play_clicked)
        self.pause_button = self.make_button("Pause", self.on_pause_clicked)
        button_grid = QGridLayout()
        button_grid.setSpacing(8)
        button_grid.addWidget(self.previous_step_button, 0, 0)
        button_grid.addWidget(self.next_step_button, 0, 1)
        button_grid.addWidget(self.play_button, 1, 0)
        button_grid.addWidget(self.pause_button, 1, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(8)
        layout.addWidget(title)
        layout.addWidget(self.ac3_status_label)
        layout.addWidget(self.current_cell_label)
        layout.addWidget(self.current_domain_label)
        layout.addWidget(self.removed_values_label)
        layout.addWidget(self.before_domain_label)
        layout.addWidget(self.after_domain_label)
        layout.addWidget(self.solve_time_label)
        layout.addStretch()
        layout.addLayout(speed_layout)
        layout.addLayout(button_grid)
        layout.addWidget(self.progress_bar)

        self.reset_ac3_panel()
        return card

    def set_solving_enabled(self, enabled):
        self.solving_enabled = enabled
        self.solve_manual_button.setEnabled(enabled)
        self.solve_ai_button.setEnabled(enabled)
        self.solve_now_button.setEnabled(enabled)
        self.reset_button.setEnabled(enabled)

    def set_busy(self, busy):
        # While a background task runs, nothing that could start another
        # task (or change the board) can be clicked.
        for widget in (self.generate_button, self.validate_button, self.clear_button,
                       self.level_combo, self.play_mode_button, self.custom_mode_button):
            widget.setEnabled(not busy)
        if busy:
            self.locked_before_task = self.board.locked
            self.board.locked = True      # no typing while the thread works
            for button in (self.solve_manual_button, self.solve_ai_button,
                           self.solve_now_button, self.reset_button):
                button.setEnabled(False)
        else:
            self.board.locked = self.locked_before_task
            self.set_solving_enabled(self.solving_enabled)

    def run_task(self, func, on_done, busy_text):
        """Run func() in a QThread. When it ends, on_done(result) runs in the GUI thread."""
        if self.task is not None:
            return
        self.ac3_timer.stop()
        self.set_busy(True)
        self.set_status(busy_text)

        task = TaskThread(func, self)
        task.finished.connect(lambda: self.on_task_finished(task, on_done))
        self.task = task
        task.start()

    def on_task_finished(self, task, on_done):
        self.task = None
        self.set_busy(False)
        task.deleteLater()
        if task.error is not None:
            self.set_status("Error: " + task.error)
            return
        on_done(task.result)

    def closeEvent(self, event):
        # do not close the window while the thread is still running
        if self.task is not None:
            self.task.wait()
        super().closeEvent(event)

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode

        is_play = (mode == "play")

        # Controls only for "Play with AI"
        self.level_combo.setVisible(is_play)
        self.generate_button.setVisible(is_play)

        # Controls only for "Custom Sudoku"
        self.validate_button.setVisible(not is_play)
        self.clear_button.setVisible(not is_play)

        self.play_mode_button.setChecked(is_play)
        self.custom_mode_button.setChecked(not is_play)

        self.reset_ac3_panel()
        self.set_solving_enabled(False)

        if is_play:
            self.board.clear_board()
            self.board.entering_puzzle = False
            self.board.locked = True

            self.set_status("Play with AI: Generate a puzzle first. "
                            "Click a cell and type 1-9, use the arrow keys to move.")
        else:
            self.board.clear_board()
            self.board.entering_puzzle = True
            self.board.locked = False
            self.set_status("Custom Sudoku: type the numbers of your puzzle, then validate it.")
        self.board.setFocus()

    def set_status(self, text):
        self.status_label.setText(text)

    def reset_ac3_panel(self):
        self.ac3_timer.stop()
        self.ac3_steps = []
        self.ac3_index = -1
        self.ac3_base = None
        self.final_solution = None
        self.board.set_working_cell(None)
        self.ac3_status_label.setText("Waiting for AI...")
        self.current_cell_label.setText("Current cell:  -")
        self.current_domain_label.setText("Current domain:  -")
        self.removed_values_label.setText("Removed values:  -")
        self.before_domain_label.setText("Domain before:  -")
        self.after_domain_label.setText("Domain after:  -")
        self.solve_time_label.setText("Solve time:  -")
        self.progress_bar.setValue(0)

    def update_ac3_panel(self, cell, domain, removed, before, after, percent):
        self.ac3_status_label.setText("AC-3 running")
        self.current_cell_label.setText("Current cell:  " + cell)
        self.current_domain_label.setText("Current domain:  " + domain)
        self.removed_values_label.setText("Removed values:  " + removed)
        self.before_domain_label.setText("Domain before:  " + before)
        self.after_domain_label.setText("Domain after:  " + after)
        self.progress_bar.setValue(percent)

    def run_ac3(self, puzzle):
        csp = CSP(puzzle.copy())
        consistent = arc_consistency(csp)
        return csp, consistent

    def collect_ac3_steps(self, csp):
        steps = []
        for cell, records in csp.records.items():
            for record in records[1:]:
                steps.append((cell, record))
        return steps

    def compute_ac3(self, puzzle):
        # Runs in the worker thread: NO widgets here.
        start_time = time.perf_counter()
        csp, consistent = self.run_ac3(puzzle)

        solution = None
        steps = []
        if consistent:
            if all(len(domain) == 1 for domain in csp.variables.values()):
                solution = [[csp.variables[(r, c)][0] for c in range(9)] for r in range(9)]
            else:
                solution = self.find_solution(puzzle)   # backtracking
            steps = self.collect_ac3_steps(csp)

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        return {"puzzle": puzzle, "solution": solution, "steps": steps, "elapsed": elapsed_ms}

    def prepare_ac3(self, on_ready):
        # GUI part. on_ready(True/False) is called when the thread has finished.
        if self.ac3_base is not None:
            self.board.show_solution(self.ac3_base)
        puzzle = self.board.get_numbers()
        self.reset_ac3_panel()

        def finished(result):
            self.solve_time_label.setText("Solve time:  %.3f ms" % result["elapsed"])
            if result["solution"] is None:
                on_ready(False)
                return
            self.ac3_base = result["puzzle"]
            self.ac3_steps = result["steps"]
            self.final_solution = result["solution"]
            on_ready(True)

        self.run_task(lambda: self.compute_ac3(puzzle), finished, "Solving... please wait.")

    def show_ac3_step(self, index):
        self.ac3_index = index
        cell, record = self.ac3_steps[index]
        percent = int((index + 1) * 100 / len(self.ac3_steps))

        grid = self.ac3_base.copy()
        for step_cell, step_record in self.ac3_steps[:index + 1]:
            if len(step_record["after"]) == 1:
                grid[step_cell[0]][step_cell[1]] = list(step_record["after"])[0]
        if index == len(self.ac3_steps) - 1 and self.final_solution is not None:
            grid = self.final_solution
        self.board.show_solution(grid)
        self.board.set_working_cell((cell[0], cell[1]))

        self.update_ac3_panel(
            "(%d, %d)" % (cell[0] + 1, cell[1] + 1),
            str(record["after"]),
            str(record["removed"]),
            str(record["before"]),
            str(record["after"]),
            percent,
        )
        if index == len(self.ac3_steps) - 1:
            self.ac3_status_label.setText("AC-3 finished")
            self.board.set_working_cell(None)

    def on_speed_changed(self, value):
        self.speed_label.setText("Speed: %d" % value)
        self.ac3_timer.setInterval(1100 - value * 100)

    def on_generate_clicked(self):
        level = self.level_combo.currentData()

        # Lock the board immediately
        self.board.locked = True
        self.board.solution = None
        self.board.marks = {}

        self.set_solving_enabled(False)
        self.reset_ac3_panel()

        def finished(puzzle):
            self.board.load_puzzle(puzzle)
            self.board.locked = True
            self.board.entering_puzzle = False

            self.set_solving_enabled(True)
            self.set_status("Puzzle generated. Click Solve Manual to start entering numbers.")

        self.run_task(lambda: generate_board(level).board, finished, "Generating puzzle...")

    def on_solve_ai_clicked(self):
        self.prepare_ac3(self.after_solve_ai)

    def after_solve_ai(self, ok):
        if not ok:
            self.set_status("Solve with AI: this puzzle has no solution.")
            return

        if self.ac3_steps:
            self.show_ac3_step(0)
        else:
            self.board.show_solution(self.final_solution)
        self.set_status("Solve with AI: use Next Step or Play to watch AC-3 work; "
                        "the last step shows the full solution.")

    def on_solve_now_clicked(self):
        self.ac3_timer.stop()
        if self.final_solution is None:
            self.prepare_ac3(self.after_solve_now)
        else:
            self.after_solve_now(True)

    def after_solve_now(self, ok):
        if not ok:
            self.set_status("Solve Instantly: this puzzle has no solution.")
            return

        if self.ac3_steps:
            self.show_ac3_step(len(self.ac3_steps) - 1)
        else:
            self.board.show_solution(self.final_solution)
        self.set_status("Solve Instantly: the puzzle is solved.")

    def find_solution(self, puzzle):
        # Runs in the worker thread. AC-3 + backtracking from solver.py;
        # solve() fills csp.board in place.
        csp = CSP(np.array(puzzle, dtype=np.int64).copy())
        if solve(csp):
            return csp.board.tolist()
        return None

    def on_solve_manual_clicked(self):
        self.ac3_timer.stop()
        self.board.reset_user_numbers()
        self.board.solution = None
        self.board.marks = {}
        self.board.locked = False

        self.set_status("Solve Manual: type your numbers. Green means solvable; red means unsolvable.")

        self.board.setFocus()
        self.board.update()

    def check_puzzle(self, puzzle):
        # Runs in the worker thread.
        csp = CSP(np.array(puzzle, dtype=np.int64).copy())
        if not is_valid_clue(csp):
            return "conflict"
        if not is_solvable(csp):
            return "unsolvable"
        return "ok"

    def on_validate_clicked(self):
        puzzle = self.board.get_numbers()
        if not puzzle.any():
            self.set_status("Validate Puzzle: type some numbers first.")
            return

        def finished(result):
            if result == "conflict":
                self.set_status("Validate Puzzle: two equal numbers share a row, column or box. "
                                "Fix it and validate again.")
                return
            if result == "unsolvable":
                self.set_status("Validate Puzzle: no conflicts, but this puzzle has no solution.")
                return
            self.board.load_puzzle(puzzle)
            self.board.entering_puzzle = False
            self.board.locked = True
            self.set_solving_enabled(True)
            self.set_status("Validate Puzzle: no conflicts found. Click Solve Manual to start entering numbers.")

        self.run_task(lambda: self.check_puzzle(puzzle), finished, "Validating the puzzle...")

    def on_clear_clicked(self):
        self.board.clear_board()
        self.board.entering_puzzle = True
        self.set_solving_enabled(False)
        self.reset_ac3_panel()
        self.set_status("Board cleared. Type a new puzzle and validate it.")

    def on_reset_clicked(self):
        self.board.reset_user_numbers()   # keeps only the original numbers
        self.reset_ac3_panel()
        self.set_status("Reset: removed every number that is not part of the original puzzle.")

    def on_previous_clicked(self):
        self.ac3_timer.stop()
        if self.ac3_steps and self.ac3_index > 0:
            self.show_ac3_step(self.ac3_index - 1)

    def on_next_clicked(self):
        self.ac3_timer.stop()
        if self.ac3_steps and self.ac3_index < len(self.ac3_steps) - 1:
            self.show_ac3_step(self.ac3_index + 1)

    def on_play_clicked(self):
        if not self.ac3_steps:
            self.set_status("AC-3 controls: run Solve with AI first.")
            return
        if self.ac3_index >= len(self.ac3_steps) - 1:
            self.show_ac3_step(0)
        self.ac3_timer.start()

    def on_pause_clicked(self):
        self.ac3_timer.stop()

    def on_ac3_timer(self):
        if self.ac3_index < len(self.ac3_steps) - 1:
            self.show_ac3_step(self.ac3_index + 1)
        else:
            self.ac3_timer.stop()