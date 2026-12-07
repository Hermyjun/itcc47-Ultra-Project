
"""Seeded terrain generation for the admitted introductory families."""

import random

from src.api import (
    Terrain,
    TerrainGenerationSpec,
    TerrainTopology,
    GenerationFailure
)


class TerrainGenerator:

    def __init__(self) -> None:
        pass

    @staticmethod
    def _bent_path(
        rows: int,
        columns: int,
        target: int,
        rng: random.Random
    ):
        """Build one connected, non-self-touching L-shaped simple path."""

        choices = []

        for horizontal in range(2, min(columns, target - 1) + 1):
            vertical = target - horizontal + 1

            if 2 <= vertical <= rows:
                choices.append((horizontal, vertical))

        if not choices:
            raise GenerationFailure(
                "TerrainGenerator",
                "A bent path of the requested size does not fit."
            )

        horizontal, vertical = rng.choice(choices)

        # Keep the two arms on adjacent board edges.
        # Their only intersection is the corner.
        return (
            {(0, column) for column in range(horizontal)}
            |
            {
                (row, horizontal - 1)
                for row in range(1, vertical)
            }
        )

    @staticmethod
    def _branching_tree(
        rows: int,
        columns: int,
        target: int,
        rng: random.Random
    ):
        """Grow an induced tree from a degree-three-or-more central tile."""

        neighbors = (
            (-1, 0),
            (1, 0),
            (0, -1),
            (0, 1)
        )

        # Find possible central positions.
        centers = [
            (row, column)
            for row in range(rows)
            for column in range(columns)
            if sum(
                0 <= row + dr < rows
                and 0 <= column + dc < columns
                for dr, dc in neighbors
            ) >= 3
        ]

        rng.shuffle(centers)

        # Try a limited number of possible centers.
        for center in centers[:min(len(centers), 64)]:

            adjacent = [
                (center[0] + dr, center[1] + dc)
                for dr, dc in neighbors
                if (
                    0 <= center[0] + dr < rows
                    and 0 <= center[1] + dc < columns
                )
            ]

            rng.shuffle(adjacent)

            if target < 4:
                break

            # Start with a center and three adjacent tiles.
            cells = {center, *adjacent[:3]}

            # Try growing the tree within a limited number of attempts.
            for _ in range(max(1, min(128, rows * columns * 2))):

                if len(cells) == target:
                    return cells

                frontier = set()

                # Find empty positions touching exactly one existing tile.
                for row, column in cells:

                    for dr, dc in neighbors:
                        position = (row + dr, column + dc)

                        if (
                            0 <= position[0] < rows
                            and 0 <= position[1] < columns
                            and position not in cells
                            and sum(
                                (
                                    position[0] + ar,
                                    position[1] + ac
                                ) in cells
                                for ar, ac in neighbors
                            ) == 1
                        ):
                            frontier.add(position)

                if not frontier:
                    break

                # Randomly add one valid neighboring position.
                candidates = sorted(frontier)
                cells.add(rng.choice(candidates))

        raise GenerationFailure(
            "TerrainGenerator",
            "A branching tree of the requested size does not fit."
        )

    def generate_terrain(
        self,
        specification: TerrainGenerationSpec,
        seed: int
    ) -> Terrain:

        # Validate the terrain request.
        if (
            type(specification) is not TerrainGenerationSpec
            or type(seed) is not int
            or seed < 0
        ):
            raise GenerationFailure(
                "TerrainGenerator",
                "Invalid terrain request."
            )

        # Create a random number generator using the given seed.
        rng = random.Random(seed)

        rows = specification.rows
        columns = specification.columns

        # Choose the number of open floor tiles.
        if specification.min_open_tiles < 1:
            target = rng.randint(
                specification.min_open_tiles,
                specification.max_open_tiles
            )
        else:
            target = rng.randint(
                specification.min_open_tiles,
                specification.max_open_tiles
            )

        if target < 1:
            raise GenerationFailure(
                "TerrainGenerator",
                "At least one floor tile is required."
            )

        topology = specification.topology

        # Generate a straight path.
        if topology is TerrainTopology.STRAIGHT_PATH:

            length = target

            if length <= columns:
                cells = {
                    (0, column)
                    for column in range(length)
                }

            elif length <= rows:
                cells = {
                    (row, 0)
                    for row in range(length)
                }

            else:
                raise GenerationFailure(
                    "TerrainGenerator",
                    "Straight path does not fit in one row or column."
                )

        # Generate a bent path.
        elif topology is TerrainTopology.BENT_PATH:

            cells = self._bent_path(
                rows,
                columns,
                target,
                rng
            )

        # Generate a branching tree.
        elif topology is TerrainTopology.BRANCHING_TREE:

            cells = self._branching_tree(
                rows,
                columns,
                target,
                rng
            )

        # Generate general connected terrain.
        else:

            # Start with one random floor tile.
            cells = {
                (
                    rng.randrange(rows),
                    rng.randrange(columns)
                )
            }

            # Continue adding neighboring floor tiles.
            while len(cells) < target:

                frontier = set()

                for row, column in cells:

                    for position in (
                        (row - 1, column),
                        (row + 1, column),
                        (row, column - 1),
                        (row, column + 1)
                    ):

                        if (
                            0 <= position[0] < rows
                            and 0 <= position[1] < columns
                            and position not in cells
                        ):
                            frontier.add(position)

                if not frontier:
                    raise GenerationFailure(
                        "TerrainGenerator",
                        "Unable to grow connected terrain."
                    )

                cells.add(rng.choice(sorted(frontier)))

        # Convert the generated positions into a terrain grid.
        grid = tuple(
            ''.join(
                '.' if (row, column) in cells else '#'
                for column in range(columns)
            )
            for row in range(rows)
        )

        # Return the completed terrain.
        return Terrain(grid)
