"""[designed: T401, #1222] What a watched computer match holds at its half time or its end, read without a decision.

[confirmed: opengoal2 98663526, matchday.pas, `pre_half_sequence` 0791:9A32 and `run_match` 0791:F1F6] The original draws its board and
waits for a key there whoever plays; the engine asks nothing, as no side is managed. The worker reads the current records
(`season_worker`, `watched_preview`) and this checks and decodes them. It is never a career and grants no edit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season import canonical_hash

SIDES = 0x9B34, 0x9B36   # [confirmed: F037] the match's two countries


def check_packet(packet, *, request, event_count):
    """The reply for this request at this point of this match, with the state its hash names; anything else raises ValueError."""
    if (not isinstance(packet, dict) or set(packet) != {'request', 'action', 'preview', 'state'}
            or type(packet['request']) is not int or packet['request'] != request or packet['action'] != 'watched_preview'):
        raise ValueError('invalid watched-match reply')
    meta = packet['preview']
    if (not isinstance(meta, dict) or set(meta) != {'schema', 'event_count', 'over', 'state_hash'}
            or meta['schema'] != 'goal2/watched-preview/1' or type(meta['over']) is not bool
            or type(meta['event_count']) is not int or meta['event_count'] != event_count
            or meta['state_hash'] != canonical_hash(packet['state'])):
        raise ValueError('watched-match reply belongs to another point of the match')
    return meta


@dataclass(frozen=True)
class WatchedMatchView:
    sides: tuple
    over: bool
    image: Image = field(repr=False)

    @classmethod
    def from_packet(cls, packet, *, request, event_count, over, sides):
        if check_packet(packet, request=request, event_count=event_count)['over'] is not over:
            raise ValueError('watched-match reply belongs to another half of the match')
        image = Image.from_state(packet['state'], engine_tables.load())
        if tuple(image.rd(at) for at in SIDES) != tuple(sides):
            raise ValueError('watched-match reply belongs to another match')
        return cls(tuple(sides), over, image)

    def display_state(self, identities):
        from goal2.desktop.native_match_model import watched_state
        return watched_state(self.image, identities)
