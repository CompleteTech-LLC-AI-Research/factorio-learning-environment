"""Regression tests: GameState serialization must not wipe agent inventories.

Inventory (fle/env/entities.py) is a pydantic model with extra="allow", so
item counts live in __pydantic_extra__ and `inventory.__dict__` is always {}.
GameState.to_raw() and the reset tool client previously serialized
inventories via __dict__, which silently emptied every agent inventory in
saved snapshots and on every GameState restore.
"""

import json

from fle.commons.models.game_state import GameState
from fle.env.entities import Inventory


def test_mixed_inventories_survive_a_snapshot_roundtrip():
    state = GameState(
        entities="abc",
        inventories=[
            Inventory(**{"iron-plate": 10, "coal": 5}),
            {"stone": 3},
            Inventory(**{"copper-cable": 7, "coal": 1}),
        ],
        research=None,
    )
    expected = [
        {"iron-plate": 10, "coal": 5},
        {"stone": 3},
        {"copper-cable": 7, "coal": 1},
    ]

    raw = state.to_raw()

    assert json.loads(raw)["inventories"] == expected
    assert GameState.parse_raw(raw).inventories == expected


class TestResetClientInventorySerialization:
    def test_inventory_objects_serialize_to_item_counts(self):
        """The reset tool sends inventories to Lua as JSON; Inventory objects
        must serialize to their item counts, not to an empty __dict__."""
        from fle.env.tools.admin.reset.client import Reset

        # Replicate the client's serialization logic on a mixed input list
        # without needing a live connection: exercise __call__'s conversion
        # by monkeypatching execute.
        captured = {}

        class FakeReset(Reset):
            def __init__(self):  # bypass Tool/connection setup entirely
                pass

            def execute(self, inventories_json, *args):
                captured["json"] = inventories_json
                return True, 0.0

        FakeReset()(
            inventories=[Inventory(**{"iron-plate": 4}), {"stone": 2}],
            reset_position=False,
        )
        sent = json.loads(captured["json"])
        assert sent == [{"iron-plate": 4}, {"stone": 2}]
