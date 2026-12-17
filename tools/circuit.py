"""Four-switch boards. Bit zero is the leftmost light."""
from itertools import combinations

CENTERS = (44, 100, 156, 212)


def solution(board):
    # Toggles commute and two presses cancel. Try each subset once.
    for count in range(1, 5):
        for chosen in combinations(range(4), count):
            lights = board["initial"]
            for i in chosen:
                lights ^= board["switches"][i]
            if lights == 15:
                return [i + 1 for i in chosen]
    return None


def describe(game):
    boards = game["circuit"]["boards"]
    pages = game["sections"]["pages"]
    if len(pages) != len(boards):
        raise ValueError("$.circuit.boards: provide one board per page")
    result = []
    for j, (board, page) in enumerate(zip(boards, pages)):
        path = f"$.circuit.boards[{j}]"
        order = solution(board)
        if not order:
            raise ValueError(f"{path}: no switch combination lights all four lamps")
        floors = []
        for i, x in enumerate(CENTERS):
            top = 191
            if board["raised"] & (1 << i):
                for a, b, y in page["platforms"]:
                    if a + 12 <= x <= b - 12:
                        top = y
                        break
                else:
                    raise ValueError(
                        f"{path}.raised: switch {i + 1} needs 12px of ledge on both sides"
                    )
            floors.append(top)
        result.append(dict(name=page["name"], feet=floors, solution=order))
    return dict(
        centers=list(CENTERS),
        boards=result,
        minimum_presses=sum(len(b["solution"]) for b in result),
    )


def declarations(game):
    info = describe(game)
    boards = game["circuit"]["boards"]
    yield "#define HAS_CIRCUIT 1"
    yield "#define CIRCUIT_PAR " + str(info["minimum_presses"])
    for key, data in (
        ("switch_x", CENTERS),
        ("switch_y", [y * 20 for b in info["boards"] for y in b["feet"]]),
        ("marker_y", [y for b in info["boards"] for y in b["feet"]]),
        ("lamp_seed", [b["initial"] for b in boards]),
    ):
        yield "const s16 " + key + "[]={" + ",".join(map(str, data)) + "};"
