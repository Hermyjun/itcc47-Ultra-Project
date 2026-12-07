
"""Snapshot-driven controller using BFS routing and explicit interactions."""

from collections import deque

from src.api import (
    WorldAction,
    WorldActionType as A,
    WorldSnapshot,
    Position
)


class AgentController:

    def __init__(self):
        pass

    def choose_action(
        self,
        state: WorldSnapshot,
        agent_id: str
    ) -> WorldAction:

        # Get the current game information.
        level = state.level
        terrain = state.terrain
        current = state.agent_position

        # Exit if the explorer has reached the exit.
        if current == state.exit_position:
            return WorldAction(A.EXIT)

        # Get collected artifacts and defeated enemies.
        collected = set(state.collected_artifact_ids)
        defeated = set(state.defeated_enemy_ids)

        # Collect an artifact on the current tile.
        for art in level.artifacts:
            if art.artifact_id not in collected and art.position == current:
                return WorldAction(
                    A.COLLECT,
                    target_id=art.artifact_id
                )

        # Identify patrol enemies and static enemies.
        patrol_ids = {
            p.enemy_id for p in level.patrols
        }

        static = {
            e.position: e
            for e in level.enemies
            if e.enemy_id not in defeated
            and e.enemy_id not in patrol_ids
        }

        patrols = {
            o.position
            for o in state.enemy_observations
            if o.position is not None and o.phase is not None
        }

        # Possible movement directions.
        directions = (
            (A.MOVE_NORTH, Position(-1, 0)),
            (A.MOVE_SOUTH, Position(1, 0)),
            (A.MOVE_WEST, Position(0, -1)),
            (A.MOVE_EAST, Position(0, 1))
        )

        # Get valid neighboring positions.
        def adj(position):
            for action, delta in directions:
                next_position = Position(
                    position.row + delta.row,
                    position.column + delta.column
                )

                if terrain.is_traversable(next_position):
                    yield next_position, action

        # Positions occupied by active enemies.
        blocked = set(static) | patrols

        # Find a path to a goal using BFS.
        def route(goal):
            queue = deque([current])
            previous = {current: None}
            actions = {}

            while queue:
                position = queue.popleft()

                if position == goal:
                    break

                for next_position, action in adj(position):

                    if next_position in blocked and next_position != goal:
                        continue

                    if next_position not in previous:
                        previous[next_position] = position
                        actions[next_position] = action
                        queue.append(next_position)

            if goal not in previous:
                return None

            position = goal

            while (
                previous[position] != current
                and previous[position] is not None
            ):
                position = previous[position]

            return actions.get(position)

        # Find the nearest reachable uncollected artifact.
        # The exit is also included as a possible target.
        targets = [
            art.position
            for art in level.artifacts
            if art.artifact_id not in collected
        ]

        targets.append(state.exit_position)

        best = None
        best_distance = None

        for target in targets:

            if target in blocked:
                continue

            queue = deque([current])
            distance = {current: 0}
            first = {}

            while queue:
                position = queue.popleft()

                if position == target:
                    break

                for next_position, action in adj(position):

                    if next_position in blocked or next_position in distance:
                        continue

                    distance[next_position] = distance[position] + 1

                    if position == current:
                        first[next_position] = action
                    else:
                        first[next_position] = first[position]

                    queue.append(next_position)

            if (
                target in distance
                and (
                    best_distance is None
                    or distance[target] < best_distance
                )
            ):
                best = target
                best_distance = distance[target]

        # Move toward the nearest reachable target.
        if best is not None and best != current:

            queue = deque([current])
            distance = {current: 0}
            first = {}

            while queue:
                position = queue.popleft()

                if position == best:
                    break

                for next_position, action in adj(position):

                    if next_position in blocked or next_position in distance:
                        continue

                    distance[next_position] = distance[position] + 1

                    if position == current:
                        first[next_position] = action
                    else:
                        first[next_position] = first[position]

                    queue.append(next_position)

            if best in first:
                return WorldAction(first[best])

        # If a static enemy is beside the explorer, engage it.
        for enemy in level.enemies:

            if enemy.enemy_id in defeated or enemy.enemy_id in patrol_ids:
                continue

            if any(
                position == enemy.position
                for position, _ in adj(current)
            ):
                return WorldAction(
                    A.ENGAGE,
                    target_id=enemy.enemy_id
                )

            # Find a reachable tile beside the enemy.
            goals = [
                position
                for position, _ in adj(enemy.position)
                if position not in blocked
            ]

            for goal in goals:

                queue = deque([current])
                seen = {current}
                first = {}
                found = False

                while queue:
                    position = queue.popleft()

                    if position == goal:
                        found = True
                        break

                    for next_position, action in adj(position):

                        if next_position in blocked or next_position in seen:
                            continue

                        seen.add(next_position)

                        if position == current:
                            first[next_position] = action
                        else:
                            first[next_position] = first[position]

                        queue.append(next_position)

                if found and goal in first:
                    return WorldAction(first[goal])

        # Find a safe route toward the exit.
        action = route(state.exit_position)

        if action:
            return WorldAction(action)

        # Wait if no safe route is available.
        if A.WAIT in state.allowed_actions:
            return WorldAction.wait()

        # Return WAIT as the final fallback.
        return WorldAction.wait()
