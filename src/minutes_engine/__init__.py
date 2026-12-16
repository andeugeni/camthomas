"""Full-health minutes engine.

A separate initiative from SPS and CARMELO. It assigns each current roster
a minutes projection that sums to 240, using healthy minutes-per-game claims.
"""

from src.minutes_engine.allocate import project_minutes

__all__ = ["project_minutes"]
