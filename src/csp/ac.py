from collections import deque
from src.csp.sudoku_csp import CSP

def arc_consistency(csp : CSP) -> bool:
    # This method return True if the csp is arc consistent, otherwise False

    queue = deque(csp.arcs)

    # This method return True if there is a value removed from domain of variable_1
    # because it does not find a supporting value inside the domain of variable_2
    def revise(variable_1, variable_2):
        revised = False

        # Copy domain of variable_1, so we can remove from it while iterating.
        domain_v1 = csp.variables[variable_1].copy()
        domain_v2 = csp.variables[variable_2]

        before = csp.variables[variable_1].copy()

        removed_values = []

        for d1 in domain_v1:
            found_supporting = False

            for d2 in domain_v2:

                if d1 != d2:
                    found_supporting = True
                    break

            if not found_supporting:
                removed_values.append(d1)
                csp.variables[variable_1].remove(d1)
                revised = True

        if removed_values:
            after = csp.variables[variable_1].copy()

            csp.records[variable_1].append({
                "before": before,
                "removed": removed_values.copy(),
                "after": after
            })

        return revised

    while queue:
        v1, v2 = queue.popleft()

        if v1 not in csp.records:
            csp.records[v1] = [csp.variables[v1].copy()]

        if revise(v1, v2):

            # Check if there is no values in domain
            if not csp.variables[v1]:
                return False

            # Assign the value if the domain length equal 1
            if len(csp.variables[v1]) == 1:
                csp.board[v1[0]][v1[1]] = csp.variables[v1][0]

            # Recheck the neighbor that go to v1
            for neighbor in csp.neighbors[v1]:
                if neighbor == v2:
                    continue

                queue.append((neighbor, v1))

    return True