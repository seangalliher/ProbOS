"""AD-1256: what a durable store *is*, declared as data beside its owner.

ProbOS partitions durable state across dozens of SQLite files. That
partitioning is deliberate — SQLite takes one writer per file, so separate
databases are separate lock domains, and BF-826/#1290 depends on it: an error
path escapes a failing resource by writing to a *different* file behind a
*different* lock. Nothing recorded which stores exist, who owns their
lifecycle, how long their rows live, or whether a backup contains them, so
those questions were answered by reading code, one store at a time.

This module is the value layer for those answers. It is a **leaf**: it imports
nothing from ``probos``, which is what lets a declaration module in any layer
import it without inverting the layer order. A test enforces that by
AST-scanning this file's imports.

A declaration is *data about* a store, never a use of one. Nothing here opens a
connection, and no declaration module may import the store it declares —
importing a dozen store modules at declaration-load time would drag their side
effects into every ``--check``.

Nothing consumes these fields
-----------------------------
This slice records metadata and enforces nothing with it. No boot path, no
startup ordering, no degradation policy, and no error handler reads
:class:`StoreCriticality`, :class:`StoreRetention`, ``backup`` or ``restore``. A
store declared ``REQUIRED`` boots exactly the way it boots today; the vessel's
byte-level behaviour is unchanged by this module's existence.

AD-1448 and AD-1456 (#2327): ``table_records`` and ``declared_changes`` have two
readers, and neither is a part of the ship. ``scripts/check_store_registry.py``
checks their form. ``scripts/check_store_traces.py`` compares them with the SQL
of the source, and a change of a history without an answer fails the build.

That is a decision, not an omission. BF-756 (#1213) was reverted because moving
three stores into a boot path silently made them boot-critical — measured as
``DatabaseError: file is not a database`` taking down a vessel that had only
asked for agent-callable tools. If editing a *declaration* could change boot
behaviour, then a metadata edit becomes a behaviour change and this AD
reproduces that defect by construction. A consumer arrives only when AD-1270c2
owns lifecycle registrations and can act on criticality during startup unwind,
in a separately reviewed slice.

Not a load-shedding tier
------------------------
``probos.degradation.registry`` already defines ``ServiceTier``
(``ESSENTIAL`` / ``COGNITIVE`` / ``NON_ESSENTIAL``), ``ServiceClassification``
and ``ServiceTierRegistry``. That axis is **what to drop under stress**.
:class:`StoreCriticality` is **whether the vessel can boot without this file**.
The vocabularies are confusably similar and the axes are unrelated: this module
does not import ``probos.degradation``, does not map onto it, and must not be
wired to it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

__all__ = [
    "BACKUP_DISPOSITIONS",
    "CHANGE_VERBS",
    "RECORD_KINDS",
    "RESTORE_DISPOSITIONS",
    "UNOWNED_LIFECYCLE",
    "StoreCriticality",
    "StoreDeclaration",
    "StoreRetention",
    "declaration_errors",
]


class StoreCriticality(str, Enum):
    """Whether the vessel can boot without this store.

    Boot criticality, **not** load-shedding priority — see the module
    docstring. Inert in this slice: nothing reads it to make a decision.
    """

    REQUIRED = "required"
    OPTIONAL = "optional"
    FEATURE_GATED = "feature-gated"


class StoreRetention(str, Enum):
    """How this store's rows stop accumulating, if they do.

    ``UNBOUNDED`` is legal and must be written down. The point of the field is
    that "grows forever" becomes a deliberate, reviewed claim carrying a stated
    reason rather than the default nobody noticed.
    """

    #: A delete path exists and its bound is stated in ``retention_note``.
    BOUNDED = "bounded"
    #: No delete path. ``retention_note`` must say why that is acceptable.
    UNBOUNDED = "unbounded"
    #: Rows expire only when a different store's rows do; name it in the note.
    EXTERNAL = "external"


#: What a snapshot does with this file. AD-1265 owns the semantics; this slice
#: only records which of the three a store claims.
BACKUP_DISPOSITIONS: Final[frozenset[str]] = frozenset(
    {"included", "excluded", "unknown"}
)

#: How this store comes back. AD-1266 owns the semantics.
RESTORE_DISPOSITIONS: Final[frozenset[str]] = frozenset(
    {"point-in-time", "reconstructed", "unknown"}
)

#: AD-1448 (#2327): what a table is. ``history`` is appended and not rewritten; its basis says what removes rows.
#: ``current-state`` is there for what is the case now, however it is written; its basis names the history it comes
#: from, or says that there is none or that none is named. ``working-record`` is disposable; its basis says why.
RECORD_KINDS: Final[frozenset[str]] = frozenset(
    {"history", "current-state", "working-record"}
)

#: AD-1456 (#2327): how a statement can change a table, as ``scripts/check_store_traces.py`` names it.
CHANGE_VERBS: Final[frozenset[str]] = frozenset(
    {"delete", "drop", "replace", "update", "upsert"}
)

#: Sentinel ``lifecycle_owner`` meaning "nothing calls start()/stop()".
#: A declaration must opt into this **by name**: a blank ``lifecycle_owner`` is
#: an error, because an unowned lifecycle recorded as a blank is
#: indistinguishable from one nobody looked up.
UNOWNED_LIFECYCLE: Final[str] = "unowned"


@dataclass(frozen=True, slots=True)
class StoreDeclaration:
    """Static data about one durable store, declared beside its owner.

    ``canonical_path`` is the **one** spelling of this store's file. Measured
    on the tracked tree, several stores are named two ways in ``src/`` — for
    instance ``directives.db`` and ``data/directives.db`` — and a store with two
    spellings has no identity. Recording one spelling resolves that on paper;
    it moves no file and renames nothing.

    ``companion_schema_modules`` names modules that contribute tables through
    this store owner's connection and transaction. A companion does not own
    the canonical path, connection, transaction, or lifecycle.

    ``table_records`` says what each table of the store is: ``(table, kind,
    basis)``, with a kind of ``RECORD_KINDS`` (AD-1448). Plain texts, so that a
    script can read them without an import. Empty means not yet declared.

    ``declared_changes`` answers for statements that change a history, a table
    that no code creates, or a table whose name is in a variable (written with
    ``{}``): ``(table, verb, place, statements, reason)``, with a verb of
    ``CHANGE_VERBS``, a place as ``module:Class.method`` and the number of
    statements there (AD-1456). A reason that begins with ``Filed in #N: ``
    names a loss that is on record and not repaired.
    """

    id: str
    title: str
    owner_module: str
    owner_symbol: str
    canonical_path: str
    criticality: StoreCriticality
    lifecycle_owner: str
    retention: StoreRetention
    backup: str
    restore: str
    retention_note: str = ""
    reconstruction: str = ""
    notes: str = ""
    companion_schema_modules: tuple[str, ...] = ()
    table_records: tuple[tuple[str, str, str], ...] = ()
    declared_changes: tuple[tuple[str, str, str, int, str], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Render as a JSON-safe mapping."""
        payload = {
            "id": self.id,
            "title": self.title,
            "owner_module": self.owner_module,
            "owner_symbol": self.owner_symbol,
            "canonical_path": self.canonical_path,
            "criticality": self.criticality.value,
            "lifecycle_owner": self.lifecycle_owner,
            "retention": self.retention.value,
            "backup": self.backup,
            "restore": self.restore,
            "retention_note": self.retention_note,
            "reconstruction": self.reconstruction,
            "notes": self.notes,
        }
        if self.companion_schema_modules:
            payload["companion_schema_modules"] = list(
                self.companion_schema_modules
            )
        if self.table_records:
            payload["table_records"] = [list(record) for record in self.table_records]
        if self.declared_changes:
            payload["declared_changes"] = [list(change) for change in self.declared_changes]
        return payload

    @property
    def owner_path(self) -> str:
        """The dotted ``module.Symbol`` this declaration points at."""
        return f"{self.owner_module}.{self.owner_symbol}"


#: Fields that must be present and non-blank on every declaration.
_REQUIRED_TEXT_FIELDS: Final[tuple[str, ...]] = (
    "id",
    "title",
    "owner_module",
    "owner_symbol",
    "canonical_path",
    "lifecycle_owner",
)


def _table_record_problems(where: str, records: object) -> list[str]:
    """AD-1448: every schema problem with a declaration's ``table_records``."""
    if not isinstance(records, tuple):
        return [f"{where}: 'table_records' must be a tuple of (table, kind, basis)"]
    problems: list[str] = []
    seen: set[str] = set()
    for record in records:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or any(not isinstance(text, str) or not text.strip() for text in record)
        ):
            problems.append(f"{where}: table record {record!r} must be three texts that are not blank")
            continue
        table, kind, _basis = record
        if kind not in RECORD_KINDS:
            problems.append(f"{where}: table {table!r} has the kind {kind!r}, not one of {sorted(RECORD_KINDS)}")
        if table in seen:
            problems.append(f"{where}: table {table!r} is declared twice")
        seen.add(table)
    return problems


def _declared_change_problems(where: str, changes: object) -> list[str]:
    """AD-1456: every schema problem with a declaration's ``declared_changes``."""
    if not isinstance(changes, tuple):
        return [f"{where}: 'declared_changes' must be a tuple of (table, verb, place, statements, reason)"]
    problems: list[str] = []
    answered: set[tuple[str, str, str]] = set()
    for change in changes:
        if (
            not isinstance(change, tuple)
            or len(change) != 5
            or any(not isinstance(text, str) or not text.strip() for text in (*change[:3], change[4]))
            or type(change[3]) is not int
            or change[3] < 1
        ):
            problems.append(
                f"{where}: declared change {change!r} must be a table, a verb, a place, a count from 1 and a reason"
            )
            continue
        table, verb, place, _statements, _reason = change
        if verb not in CHANGE_VERBS:
            problems.append(f"{where}: table {table!r} has the verb {verb!r}, not one of {sorted(CHANGE_VERBS)}")
        if not all(part.strip() for part in place.partition(":")):
            problems.append(f"{where}: table {table!r} has the place {place!r}, not one as module:Class.method")
        key = (table, verb, place)
        if key in answered:
            problems.append(f"{where}: table {table!r} has two answers for {verb} in {place}")
        answered.add(key)
    return problems


def declaration_errors(declaration: StoreDeclaration) -> tuple[str, ...]:
    """Every schema problem with this declaration, or an empty tuple.

    Returns rather than raises, and accumulates rather than stopping at the
    first fault, so one malformed declaration reports all of its problems in a
    single pass instead of one per re-run. Validation deliberately does **not**
    live in ``__post_init__``: a raise there would make the whole declaration
    module unimportable, converting a single bad row into a silently missing
    layer.
    """
    problems: list[str] = []
    where = declaration.id.strip() or "<blank id>"

    for field_name in _REQUIRED_TEXT_FIELDS:
        value = getattr(declaration, field_name)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{where}: {field_name!r} is missing or blank")

    if not isinstance(declaration.criticality, StoreCriticality):
        problems.append(
            f"{where}: criticality {declaration.criticality!r} is not one of "
            f"{[member.value for member in StoreCriticality]}"
        )
    if not isinstance(declaration.retention, StoreRetention):
        problems.append(
            f"{where}: retention {declaration.retention!r} is not one of "
            f"{[member.value for member in StoreRetention]}"
        )
    if declaration.backup not in BACKUP_DISPOSITIONS:
        problems.append(
            f"{where}: backup {declaration.backup!r} is not one of "
            f"{sorted(BACKUP_DISPOSITIONS)}"
        )
    if declaration.restore not in RESTORE_DISPOSITIONS:
        problems.append(
            f"{where}: restore {declaration.restore!r} is not one of "
            f"{sorted(RESTORE_DISPOSITIONS)}"
        )

    # Conditional requirements. These are the mechanism by which "unbounded,
    # but deliberately and in writing" is enforced -- a blank note where the
    # enum demands one is an error, not a warning.
    if declaration.retention is not StoreRetention.BOUNDED and not (
        declaration.retention_note.strip()
    ):
        problems.append(
            f"{where}: retention is {getattr(declaration.retention, 'value', declaration.retention)!r} "
            "so 'retention_note' is required and must say why rows never expire "
            "or which store's retention governs them"
        )
    if declaration.restore == "reconstructed" and not declaration.reconstruction.strip():
        problems.append(
            f"{where}: restore is 'reconstructed' so 'reconstruction' is "
            "required and must name how the data comes back"
        )
    if declaration.restore != "reconstructed" and declaration.reconstruction.strip():
        problems.append(
            f"{where}: 'reconstruction' is set but restore is "
            f"{declaration.restore!r}; a reconstruction method only means "
            "something when restore is 'reconstructed'"
        )
    companions = declaration.companion_schema_modules
    if not isinstance(companions, tuple):
        problems.append(
            f"{where}: 'companion_schema_modules' must be a tuple of module names"
        )
    else:
        seen_companions: set[str] = set()
        for companion in companions:
            if not isinstance(companion, str) or not companion.strip():
                problems.append(
                    f"{where}: 'companion_schema_modules' members must be "
                    "non-blank strings"
                )
                continue
            if companion in seen_companions:
                problems.append(
                    f"{where}: duplicate companion schema module {companion!r}"
                )
            seen_companions.add(companion)
            if companion == declaration.owner_module:
                problems.append(
                    f"{where}: owner_module {companion!r} cannot also be its "
                    "own companion schema module"
                )
    problems.extend(_table_record_problems(where, declaration.table_records))
    problems.extend(_declared_change_problems(where, declaration.declared_changes))
    return tuple(problems)
