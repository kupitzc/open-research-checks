"""Verify the fixed one- and two-rung restriction proofs on a symbolic boundary.

The old end vertices receive two signals from the untouched prefix. Leaves
are checked on every assignment to these signals. Essentiality is tested even
with both incoming signals zero, a realizable setting for every prefix length.
"""
def pin(x, value, child):
    return (x, {value: child})


def either(x, zero, one):
    return (x, {0: zero, 1: one})


def end_table(columns):
    local_count = 5 * columns - 2
    count = local_count + 2
    assignments = 1 << count
    ones = (1 << assignments) - 1
    wires = []
    for i in range(count):
        half = 1 << i
        pattern = ((1 << half) - 1) << half
        wires.append(pattern * (ones // ((1 << (2 * half)) - 1)))
    clauses = wires[:2 * columns]
    clauses[0] |= wires[-2]
    clauses[1] |= wires[-1]
    for i in range(columns):
        for side in (0, 1):
            clauses[2*i+side] |= wires[2*columns+i]
    for i in range(columns-1):
        for side in (0, 1):
            rail = wires[3*columns+2*i+side]
            clauses[2*i+side] |= rail
            clauses[2*i+side+2] |= rail
    value = ones
    for clause in clauses:
        value &= clause
    return wires, ones, value


def verify(columns, tree, old_bits):
    wires, ones, value = end_table(columns)
    p, q, z = (wires[i] for i in old_bits)
    expected = (p | z | wires[-2]) & (q | z | wires[-1])

    def cofactor(output, x, bit):
        step = 1 << x
        low = ((output >> step) if bit else output) & (ones ^ wires[x])
        return low | (low << step)

    def visit(node, output):
        if node is None:
            if output != expected:
                raise ValueError("Leaf does not restore the old ladder for every prefix")
            return 0
        x, branches = node
        children = [cofactor(output, x, bit) for bit in (0, 1)]
        prefix_zero = ones ^ (wires[-2] | wires[-1])
        if not (children[0] ^ children[1]) & prefix_zero:
            raise ValueError(f"Input {x} is inessential on the chosen prefix")
        if len(branches) == 2:
            essential = sum(bool((cofactor(output, i, 0) ^ cofactor(output, i, 1)) & prefix_zero)
                            for i in range(len(wires)-2))
            if essential < 3:
                raise ValueError("Two-deletion rule requires at least three essential inputs")
        return len(branches) + min(visit(next_node, children[bit])
                                   for bit, next_node in branches.items())

    return visit(tree, value)


def two_column_branch(x, y):
    if_zero = pin(8, 1, either(y, pin(7, 1, None), pin(7, 1, None)))
    if_one = pin(7, 0, either(8, pin(y, 1, None), pin(y, 1, None)))
    return either(x, if_zero, if_one)


if __name__ == "__main__":
    tree = pin(6, 0, pin(1, 0, pin(3, 0, either(2, pin(5, 1, None), pin(5, 1, None)))))
    one = verify(2, tree, (0, 7, 4))
    tree = either(5, two_column_branch(11, 12), two_column_branch(12, 11))
    for x in reversed(range(5)):
        tree = pin(x, 0, tree)
    two = verify(3, tree, (9, 10, 6))
    if (one, two) != (6, 13):
        raise ValueError((one, two))
    print("All forced inputs essential, both-value splits valid, and all leaves restore F_k.")
    print("Universal lower increments: +6 for one added rung; +13 for two.")
