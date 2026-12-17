"""Per-domain declarations of the ``EventType`` members (AD-1433, #1991).

Each module holds one plain class whose upper-case attributes are member names bound to their
event type strings: one contiguous run of the class body that ``probos.events`` had before AD-1433,
moved unchanged. ``probos.events`` composes the classes, in the order of its ``_DECLARATIONS``,
into the one ``EventType``; import ``EventType`` from ``probos.events``, not these classes.
A new member goes into the module whose groups it joins, and needs its AD-1195 row in
``probos/event_persistence.py`` as before. These modules import nothing (both rules are pinned
by ``tests/test_ad1433_eventtype_declarations.py``).
"""
