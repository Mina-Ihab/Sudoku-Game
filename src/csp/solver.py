import copy
from src.csp.sudoku_csp import CSP
from enum import IntEnum
import numpy as np
from src.csp.ac import arc_consistency

class Level(IntEnum):
    EASY = 40
    MEDIUM = 30
    HARD = 25

def most_constraint_variable(csp: CSP):
    dict_domain = csp.variables
    row, col, min_domain, domain = -1, -1, 10, [] # invalid numbers intials
    
    for i in range(9):
        for j in range(9):
            domain_now = dict_domain[(i,j)]

            if csp.board[i][j] == 0 and len(domain_now) < min_domain:
                min_domain = len(domain_now)
                row = i
                col = j
                domain = domain_now
    
    return row, col, domain

def least_constraining_value(csp: CSP, domain: dict):
    dict_neighbors = csp.neighbors
    row, col, _ = most_constraint_variable(csp) 
    value, min_constraint = 10 , float('inf')
    
    for v in domain:
        constraint = 0

        for neighbor in dict_neighbors[(row, col)]:
            domain_now = csp.variables[neighbor]

            if v in domain_now:
                constraint += 1

        if constraint < min_constraint:
            value = v 
            min_constraint = constraint

    return value

def backtrack_search(csp: CSP):
    board = csp.board

    if not np.any(board == 0):
        return True

    if arc_consistency(csp) == False:
        return False

    row, col, variable = most_constraint_variable(csp)
    dict_domain_now = variable.copy()
    
    while dict_domain_now:
        value = least_constraining_value(csp, dict_domain_now)
        dict_domain_now.remove(value)

        save_domain = copy.deepcopy(csp.variables) # as ac3 edit variables directly we need retore all them if wrong assign
        save_board = board.copy() # as ac3 edit board directly we need retore all them if wrong assign

        board[row][col] = value
        csp.variables[(row, col)] = [value]

        if arc_consistency(csp):
            if backtrack_search(csp):
                return True

        csp.board = save_board
        csp.variables = save_domain

    return False

def is_valid_clue(csp: CSP):
    for i in range(9):
        row_values = csp.board[i, :]
        row_values = row_values[row_values != 0]  # Exclude zeros
        if len(set(row_values)) != len(row_values):
            return False

    for j in range(9):
        col_values = csp.board[:, j]
        col_values = col_values[col_values != 0]
        if len(set(col_values)) != len(col_values):
            return False
        
    for i in range(0, 9, 3):
        for j in range(0, 9, 3):
            square_values = csp.board[i:i+3, j:j+3].flatten()
            square_values = square_values[square_values != 0]
            if len(set(square_values)) != len(square_values):
                return False

    return True

def is_solvable(csp: CSP): # for random generated board
    if not is_valid_clue(csp):
        return False

    copy_csp = copy.deepcopy(csp) # dont show result only check true or false without it ac3 will change domain permanently

    if arc_consistency(copy_csp) == False:
        return False
    
    return backtrack_search(copy_csp)

def solve(csp: CSP): # for solve directly
    if not is_valid_clue(csp):
        return False

    if arc_consistency(csp) == False:
        return False
    
    return backtrack_search(csp)

def generate_board(level: Level):
    rng = np.random.default_rng()
    board = np.zeros((9,9), dtype=int)
    
    for k in range(0, 9, 3):
        shuffle_num = rng.permutation(np.arange(1, 10))
        board[k:k+3, k:k+3] = shuffle_num.reshape((3,3))

    csp = CSP(board)
    solve(csp)

    num_remove = 81 - level
    idx_remove = rng.choice(81, size=num_remove, replace=False)
    csp.board.flat[idx_remove] = 0

    return CSP(csp.board) # make new one as have no domain edited