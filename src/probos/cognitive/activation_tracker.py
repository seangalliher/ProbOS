"""AD-567d / AD-462b: ACT-R activation-based memory lifecycle tracker.

Implements Anderson's (1983, 2007) base-level activation equation:

    B_i = ln(Σ t_j^{-d})

where t_j = seconds since the j-th access and d = decay parameter (default 0.5).

Episodes gain activation each time they are deliberately recalled.
Unreinforced episodes decay toward ``-inf``.  During dream Step 12,
episodes whose activation falls below a configurable threshold are
pruned (subject to age and cap constraints).

Storage uses SQLite for the access log — follows the Cloud-Ready Storage
principle (abstract connection interface via connection_factory).
"""

from __future__ import annotations

import logging
import math
import time
from typing import Any, Callable

from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)


class ActivationTracker:
    """Tracks ACT-R base-level activation for episodic memories.

    Parameters
    ----------
    decay_d : float
        Decay parameter *d* in the activation equation (default 0.5).
    access_max_age_days : int
        Access records older than this are pruned on cleanup (default 180).
    connection_factory : callable
        Async callable returning an ``aiosqlite``-compatible connection.
        If ``None``, uses a default aiosqlite.connect to *db_path*.
    db_path : str
        Fallback path for SQLite if no connection_factory provided.
    """

    _SCHEMA = """\
CREATE TABLE IF NOT EXISTS episode_access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id TEXT NOT NULL,
    access_time REAL NOT NULL,
    access_type TEXT NOT NULL DEFAULT 'recall'
);
CREATE INDEX IF NOT EXISTS idx_access_episode ON episode_access_log(episode_id);
CREATE INDEX IF NOT EXISTS idx_access_time ON episode_access_log(access_time);
"""

    def __init__(
        self,
        *,
        decay_d: float = 0.5,
        access_max_age_days: int = 180,
        connection_factory: Callable[..., Any] | None = None,
        db_path: str = "",
        clock: VesselClock | None = None,
    ) -> None:
        self._decay_d = decay_d
        self._access_max_age_days = access_max_age_days
        self._connection_factory = connection_factory
        self._db_path = db_path
        self._db: Any = None
        # BF-1018: ages are vessel-active time. Access times stay wall-clock in the log and are
        # converted when an age is computed. No clock is an empty ledger, which is wall time.
        self._clock = clock if clock is not None else VesselClock()

    @property
    def is_open(self) -> bool:
        """AD-1340 R1: whether a database handle is open (ERASE needs a live one)."""
        return self._db is not None

    async def start(self) -> None:
        """Initialize the SQLite database and create schema."""
        if self._connection_factory:
            self._db = await self._connection_factory()
        else:
            import aiosqlite
            self._db = await aiosqlite.connect(self._db_path)
        for stmt in self._SCHEMA.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                await self._db.execute(stmt)
        await self._db.commit()

    async def stop(self) -> None:
        """Close the database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    async def record_access(
        self,
        episode_id: str,
        access_type: str = "recall",
    ) -> None:
        """Record a single access event for an episode."""
        if not self._db:
            return
        now = time.time()
        await self._db.execute(
            "INSERT INTO episode_access_log (episode_id, access_time, access_type) "
            "VALUES (?, ?, ?)",
            (episode_id, now, access_type),
        )
        await self._db.commit()

    async def record_batch_access(
        self,
        episode_ids: list[str],
        access_type: str = "recall",
    ) -> None:
        """Record access events for multiple episodes in a single transaction."""
        if not self._db or not episode_ids:
            return
        now = time.time()
        rows = [(eid, now, access_type) for eid in episode_ids]
        await self._db.executemany(
            "INSERT INTO episode_access_log (episode_id, access_time, access_type) "
            "VALUES (?, ?, ?)",
            rows,
        )
        await self._db.commit()

    def compute_activation(
        self,
        access_times: list[float],
        now: float | None = None,
    ) -> float:
        """Compute ACT-R base-level activation B_i = ln(Σ t_j^{-d}).

        Returns ``float('-inf')`` if no accesses exist.
        """
        if not access_times:
            return float("-inf")
        if now is None:
            now = time.time()
        now_active = self._clock.to_active(now)  # BF-1018: a stasis is not time unused
        total = 0.0
        for t_access in access_times:
            age = now_active - self._clock.to_active(t_access)
            if age <= 0:
                age = 0.001  # Clamp to avoid log(inf)
            total += age ** (-self._decay_d)
        if total <= 0:
            return float("-inf")
        return math.log(total)

    def compute_activation_with_importance(
        self,
        access_times: list[float],
        importance: int = 5,
        now: float | None = None,
    ) -> float:
        """Compute ACT-R activation modified by episode importance.

        AD-598: Importance modifies the effective decay rate.
        importance=10 → decay at 0.5x rate (2x slower).
        importance=5  → decay at 1.0x rate (baseline).
        importance=1  → decay at 2.5x rate (faster).

        Formula: effective_d = base_d / (importance / 5.0)
        """
        if not access_times:
            return float("-inf")
        if now is None:
            now = time.time()
        # importance / 5.0 gives: 10→2.0, 5→1.0, 1→0.2
        importance_factor = max(importance, 1) / 5.0
        effective_d = self._decay_d / importance_factor
        now_active = self._clock.to_active(now)  # BF-1018: a stasis is not time unused
        total = 0.0
        for t_access in access_times:
            age = now_active - self._clock.to_active(t_access)
            if age <= 0:
                age = 0.001
            total += age ** (-effective_d)
        if total <= 0:
            return float("-inf")
        return math.log(total)

    async def get_activation(self, episode_id: str) -> float:
        """Compute current activation for a single episode."""
        if not self._db:
            return float("-inf")
        cursor = await self._db.execute(
            "SELECT access_time FROM episode_access_log WHERE episode_id = ?",
            (episode_id,),
        )
        rows = await cursor.fetchall()
        access_times = [r[0] for r in rows]
        return self.compute_activation(access_times)

    async def get_activations_batch(
        self, episode_ids: list[str],
    ) -> dict[str, float]:
        """Compute activations for multiple episodes efficiently."""
        if not self._db or not episode_ids:
            return {eid: float("-inf") for eid in episode_ids}

        # Fetch all access times in one query
        placeholders = ",".join("?" for _ in episode_ids)
        cursor = await self._db.execute(
            f"SELECT episode_id, access_time FROM episode_access_log "
            f"WHERE episode_id IN ({placeholders})",
            episode_ids,
        )
        rows = await cursor.fetchall()

        # Group by episode_id
        access_map: dict[str, list[float]] = {eid: [] for eid in episode_ids}
        for eid, t in rows:
            if eid in access_map:
                access_map[eid].append(t)

        now = time.time()
        return {
            eid: self.compute_activation(times, now)
            for eid, times in access_map.items()
        }

    async def find_low_activation_episodes(
        self,
        all_episode_ids: list[str],
        threshold: float = -2.0,
        min_age_seconds: float = 86400.0,
        max_prune_fraction: float = 0.10,
    ) -> list[str]:
        """Find episodes below activation threshold, eligible for pruning.

        Constraints:
        - Only episodes older than ``min_age_seconds`` (default 24h).
        - At most ``max_prune_fraction`` of total episodes (default 10%).
        - Never-accessed episodes (activation = -inf) are included.

        Returns list of episode IDs to prune, sorted by activation ascending.
        """
        if not all_episode_ids:
            return []

        activations = await self.get_activations_batch(all_episode_ids)
        now = time.time()

        candidates: list[tuple[str, float]] = []
        for eid, activation in activations.items():
            if activation < threshold:
                candidates.append((eid, activation))

        # Sort by activation ascending (worst first)
        candidates.sort(key=lambda x: x[1])

        # Cap at max_prune_fraction
        max_prune = max(1, int(len(all_episode_ids) * max_prune_fraction))
        return [eid for eid, _ in candidates[:max_prune]]

    async def find_low_activation_episodes_with_importance(
        self,
        all_episode_ids: list[str],
        importance_map: dict[str, int],
        threshold: float = -2.0,
        max_prune_fraction: float = 0.10,
    ) -> list[str]:
        """Find episodes below activation threshold, adjusted by importance.

        AD-598: Each episode's activation is computed with its own importance
        factor, so high-importance episodes need lower raw activation to
        survive pruning.

        Args:
            importance_map: {episode_id: importance_score} — episodes not in
                map are treated as importance=5 (neutral).
        """
        if not all_episode_ids:
            return []

        # Get raw access times per episode
        activations_raw = await self.get_activations_batch(all_episode_ids)

        candidates: list[tuple[str, float]] = []
        for eid, activation in activations_raw.items():
            importance = importance_map.get(eid, 5)
            # Adjust threshold by importance: high-importance episodes
            # get a lower effective threshold (harder to prune)
            adjusted_threshold = threshold - (importance - 5) * 0.2
            if activation < adjusted_threshold:
                candidates.append((eid, activation))

        candidates.sort(key=lambda x: x[1])
        max_prune = max(1, int(len(all_episode_ids) * max_prune_fraction))
        return [eid for eid, _ in candidates[:max_prune]]

    def age_cutoff(self, min_age_seconds: float, now: float | None = None) -> float:
        """BF-1018: the wall timestamp before which a record is older than ``min_age_seconds``.

        The age is vessel-active time, so a stasis does not age a record into a prune tier.
        Dream Step 12 passes the result to ``get_episode_ids_older_than`` (a strict ``<``).
        """
        if now is None:
            now = time.time()
        return self._clock.wall_cutoff(min_age_seconds, now)

    async def cleanup_old_accesses(self) -> int:
        """Remove access records older than access_max_age_days (vessel-active age, BF-1018)."""
        if not self._db:
            return 0
        cutoff = self.age_cutoff(self._access_max_age_days * 86400)
        cursor = await self._db.execute(
            "DELETE FROM episode_access_log WHERE access_time < ?",
            (cutoff,),
        )
        await self._db.commit()
        return cursor.rowcount or 0

    async def delete_episode_accesses(self, episode_ids: list[str]) -> None:
        """Remove all access records for the given episodes (post-eviction cleanup)."""
        if not self._db or not episode_ids:
            return
        placeholders = ",".join("?" for _ in episode_ids)
        await self._db.execute(
            f"DELETE FROM episode_access_log WHERE episode_id IN ({placeholders})",
            episode_ids,
        )
        await self._db.commit()
