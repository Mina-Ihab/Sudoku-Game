import numpy as np
from itertools import permutations

class CSP:
    BOARD_SIZE = 9
    SQUARE_SIZE = 3

    GENERAL_DOMAIN = list(range(1, BOARD_SIZE + 1))
    VARIABLES_SIZE = BOARD_SIZE * BOARD_SIZE

    def __init__(self, board : np.ndarray):
        self.board = board

        self.variables, self.variable_matrix = self.__generate_variables()
        self.__generate_domain()

        self.arcs, self.neighbors = self.__get_arcs()
        self.arcs = list(self.arcs)
        self.records = {}

    def __generate_variables(self):
        variables = {}
        variable_matrix = np.ndarray((self.BOARD_SIZE, self.BOARD_SIZE), tuple)

        for row in range(self.BOARD_SIZE):
            for col in range(self.BOARD_SIZE):
                variable = (row, col)
                variable_matrix[row][col] = variable
                if variable not in variables:
                    variables[variable] = None

        return variables, variable_matrix

    def __generate_domain(self):
        if len(self.variables) != self.VARIABLES_SIZE:
            raise ValueError("Variables are not initialized well.")

        for coordinate in self.variables.keys():
            value = self.board[coordinate[0]][coordinate[1]]
            domain = self.GENERAL_DOMAIN.copy()

            if value == 0:
                self.variables[coordinate] = domain
                continue

            if value not in self.GENERAL_DOMAIN:
                raise ValueError("Each cell must contain value from 1 to 9.")

            self.variables[coordinate] = [int(value)]

    def __get_arcs(self):
        if len(self.variable_matrix) != self.BOARD_SIZE or len(self.variable_matrix[0]) != self.BOARD_SIZE:
            raise ValueError("Variables are not initialized well.")

        arcs = set()
        neighbors = {}

        for i in range(self.BOARD_SIZE):
            arcs.update(permutations(self.variable_matrix[:, i], 2))
            arcs.update(permutations(self.variable_matrix[i, :], 2))

        for row in range(0, self.BOARD_SIZE, self.SQUARE_SIZE):
            for col in range(0, self.BOARD_SIZE, self.SQUARE_SIZE):
                miniboard = self.variable_matrix[row: row + self.SQUARE_SIZE, col: col + self.SQUARE_SIZE].flatten()
                arcs.update(permutations(miniboard, 2))

        for v1, v2 in arcs:
            if v1 not in neighbors:
                neighbors[v1] = []

            neighbors[v1].append(v2)

        return arcs, neighbors