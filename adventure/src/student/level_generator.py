
"""Assembly of seeded initial worlds using an injected terrain provider."""

import random
from collections import deque

from src.api import (
    LevelDefinition,
    LevelSpecification,
    TerrainGeneratorContract,
    TerrainTopology,
    Position,
    CharacterDefinition,
    ArtifactDefinition,
    EnemyDefinition,
    GenerationFailure
)


class LevelGenerator:

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        self._terrain_generator = terrain_generator

    @staticmethod
    def _neighbors(position, terrain):
        # Get the four neighboring positions.
        for neighbor in (
            Position(position.row - 1, position.column),
            Position(position.row + 1, position.column),
            Position(position.row, position.column - 1),
            Position(position.row, position.column + 1)
        ):
            if terrain.is_traversable(neighbor):
                yield neighbor

    def generate_level(
        self,
        specification: LevelSpecification,
        seed: int
    ) -> LevelDefinition:

        # Create a random number generator using the given seed.
        rng = random.Random(seed)

        # Try generating a level within the allowed number of attempts.
        for attempt in range(specification.max_attempts):

            terrain = self._terrain_generator.generate_terrain(
                specification.terrain_spec,
                seed + attempt
            )

            # Get all traversable floor positions.
            floors = [
                Position(row, column)
                for row in range(terrain.rows)
                for column in range(terrain.columns)
                if terrain.is_traversable(Position(row, column))
            ]

            # Check if there are enough floor positions.
            if (
                len(floors)
                < 2 + specification.artifact_count + specification.enemy_count
                and not specification.allow_entity_overlap
            ):
                continue

            # Select possible start and exit positions.
            endpoint_candidates = floors

            # For branching-tree topology, endpoints must be leaves.
            if specification.terrain_spec.topology is TerrainTopology.BRANCHING_TREE:

                endpoint_candidates = [
                    position
                    for position in floors
                    if sum(
                        terrain.is_traversable(
                            Position(
                                position.row + row_offset,
                                position.column + col_offset
                            )
                        )
                        for row_offset, col_offset in (
                            (-1, 0),
                            (1, 0),
                            (0, -1),
                            (0, 1)
                        )
                    ) == 1
                ]

            # Find valid start and exit pairs.
            pairs = []

            for start in endpoint_candidates:

                distances = {start: 0}
                queue = deque([start])

                # Use BFS to calculate distances from the start.
                while queue:
                    position = queue.popleft()

                    for neighbor in self._neighbors(position, terrain):

                        if neighbor not in distances:
                            distances[neighbor] = distances[position] + 1
                            queue.append(neighbor)

                # Keep pairs that satisfy the required route length.
                for end, distance in distances.items():

                    if (
                        end in endpoint_candidates
                        and end != start
                        and specification.min_route_moves <= distance
                        <= specification.max_route_moves
                    ):
                        pairs.append((start, end, distance))

            # Try another terrain if no valid pair is found.
            if not pairs:
                continue

            # Randomly choose the start and exit positions.
            start, end, _ = rng.choice(pairs)

            # Get positions where artifacts and enemies can be placed.
            eligible = [
                position
                for position in floors
                if (
                    specification.allow_entities_on_endpoints
                    or position not in (start, end)
                )
            ]

            # Check if enough positions are available.
            if (
                not specification.allow_entity_overlap
                and len(eligible)
                < specification.artifact_count + specification.enemy_count
            ):
                continue

            # Randomly select locations for artifacts and enemies.
            locations = []

            for _ in range(
                specification.artifact_count + specification.enemy_count
            ):

                if not eligible:
                    break

                position = rng.choice(eligible)
                locations.append(position)

                if not specification.allow_entity_overlap:
                    eligible.remove(position)

            # Try again if not enough locations were selected.
            if (
                len(locations)
                != specification.artifact_count + specification.enemy_count
            ):
                continue

            # Create the artifacts.
            artifacts = tuple(
                ArtifactDefinition(
                    f"artifact-{i}",
                    locations[i],
                    rng.randint(
                        specification.artifact_value_min,
                        specification.artifact_value_max
                    )
                )
                for i in range(specification.artifact_count)
            )

            # Create the enemies.
            enemies = tuple(
                EnemyDefinition(
                    f"enemy-{i}",
                    locations[specification.artifact_count + i],
                    rng.randint(
                        specification.enemy_penalty_min,
                        specification.enemy_penalty_max
                    )
                )
                for i in range(specification.enemy_count)
            )

            # Create and return the completed level.
            return LevelDefinition(
                level_id=specification.level_id,
                profile_id=specification.profile_id,
                seed=seed,
                terrain=terrain,
                start=start,
                exit=end,
                character=CharacterDefinition(specification.agent_id),
                artifacts=artifacts,
                enemies=enemies
            )

        # Raise an error if no acceptable level was generated.
        raise GenerationFailure(
            "LevelGenerator",
            "Unable to create an acceptable level within the attempt budget."
        )
