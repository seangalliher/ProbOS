"""AD-741: ``/api/config`` — operator config read/write API.

Three endpoints:

- ``GET /api/config`` returns the live :class:`SystemConfig` snapshot
  (secrets redacted), the section-descriptor registry, uptime, and a
  single-consume CSRF token for the subsequent POST.
- ``GET /api/config/yaml`` returns the current YAML text with secret
  values replaced by ``"<redacted>"``.
- ``POST /api/config`` accepts a sparse patch dict, validates it by
  constructing a fresh :class:`SystemConfig`, merges it onto the config
  file as it is on disk (#1414 item 3: an edit made since boot is kept,
  and no value the environment set is written), validates that too,
  persists it, and
  returns ``restart_required=True``. Secret-flagged paths are rejected
  with 400 ``secret_field_readonly`` — defense-in-depth alongside the
  UI's chip-only render.

CSRF token store is in-process; suitable for the single-Captain default
posture. AD-741-5 forward marker covers multi-Captain audit logging.
"""
from __future__ import annotations

import logging
import os
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import ValidationError

from probos.config import SystemConfig, drop_null_sections
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime
from probos.settings import section_registry
from probos.settings.section_registry import (
    domain_counts,
    domain_render_order,
    is_secret_field_id,
)

router = APIRouter(prefix="/api/config", tags=["config"])
logger = logging.getLogger(__name__)

# Single-consume CSRF token store, 5-min TTL.
_csrf_tokens: dict[str, float] = {}
_CSRF_TTL_SECONDS = 300

# Set in the config file only, which no agent tool may write (BF-911): a patch that names one is refused, whoever sends
# it. AD-1351: which model a crew member runs on. AD-1442 (#2336): the Captain's must-know list.
_FILE_ONLY_FIELDS: tuple[tuple[str, str], ...] = (
    ("model_routing", "crew_model_profiles"),
    ("ward_room", "must_know_kinds"),
)


def _gc_csrf() -> None:
    now = time.monotonic()
    stale = [k for k, t in _csrf_tokens.items() if now - t > _CSRF_TTL_SECONDS]
    for k in stale:
        _csrf_tokens.pop(k, None)


def _issue_csrf() -> str:
    _gc_csrf()
    tok = secrets.token_urlsafe(32)
    _csrf_tokens[tok] = time.monotonic()
    return tok


def _consume_csrf(tok: str) -> bool:
    _gc_csrf()
    return _csrf_tokens.pop(tok, None) is not None


def _redact_secrets(node: Any, out_presence: dict[str, bool], prefix: str = "") -> Any:
    """Walk a dict tree; replace secret-named leaf values with None.

    Records ``out_presence[dot_path] = bool(original_value)`` so the UI
    can render a ``Configured`` / ``Not configured`` chip without seeing
    the secret value itself.
    """
    if isinstance(node, dict):
        new: dict[str, Any] = {}
        for k, v in node.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                new[k] = _redact_secrets(v, out_presence, path)
            elif is_secret_field_id(path):
                out_presence[path] = bool(v)
                new[k] = None
            else:
                new[k] = v
        return new
    return node


def _scrub_secrets_for_yaml(node: Any, prefix: str = "") -> Any:
    if isinstance(node, dict):
        new: dict[str, Any] = {}
        for k, v in node.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                new[k] = _scrub_secrets_for_yaml(v, path)
            elif is_secret_field_id(path) and v:
                new[k] = "<redacted>"
            else:
                new[k] = v
        return new
    return node


def _flatten_dot_paths(node: Any, prefix: str = "") -> list[str]:
    out: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.extend(_flatten_dot_paths(v, path))
            else:
                out.append(path)
    return out


def _deep_merge(base: dict, patch: dict) -> dict:
    """Merge ``patch`` into a copy of ``base``. Lists overwrite entirely."""
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _diff_paths(before: dict, after: dict, prefix: str = "") -> list[str]:
    """Return the dot-paths whose values differ between two snapshots."""
    out: list[str] = []
    keys = set(before) | set(after)
    for k in sorted(keys):
        path = f"{prefix}.{k}" if prefix else k
        bv = before.get(k)
        av = after.get(k)
        if isinstance(bv, dict) and isinstance(av, dict):
            out.extend(_diff_paths(bv, av, path))
        elif bv != av:
            out.append(path)
    return out


class _ConfigUnreadable(Exception):
    """The config file, or the mapping a save would write, cannot be used; ``str()`` is a reason that quotes none of it."""


def _read_disk_mapping(path: Path) -> dict[str, Any]:
    """#1414 item 3: the config file's sections as they are on disk; ``{}`` when it does not exist.

    Top-level sections that parse as None (every value commented out) are dropped by the helper
    load_config uses. Raises _ConfigUnreadable when the file cannot be checked for or read, is not
    UTF-8, is not YAML or its top level is not a mapping; the reason never quotes the file, since a
    YAML error's own text holds the offending line. Any exception from the parse counts as not YAML:
    besides YAMLError, PyYAML raises ValueError for an impossible date or an integer of over 4,300
    digits, RecursionError for deep nesting and, from its constructors, KeyError (!!bool on a
    non-boolean), IndexError (an empty !!int or !!float), AttributeError (!!timestamp on a non-date)
    and OverflowError (a long sexagesimal float). load_config fails on each such file at boot.
    The existence check is load_config's own, inside the OSError guard: Path.exists() lets an EACCES
    from stat through.
    """
    try:
        if not path.exists():
            return {}
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise _ConfigUnreadable("not valid UTF-8 text") from None
    except OSError as exc:
        raise _ConfigUnreadable(f"unreadable ({type(exc).__name__})") from None
    try:
        document = yaml.safe_load(text)
    except Exception:  # any type, as the docstring says: PyYAML's constructors raise several besides YAMLError
        raise _ConfigUnreadable("not valid YAML") from None
    if document is None:
        return {}
    if not isinstance(document, dict):
        raise _ConfigUnreadable("not a mapping of config sections")
    return drop_null_sections(document)


def _write_yaml_atomic(path: str, data: dict) -> None:
    p = Path(path)
    header = f"# Edited via HXI {time.strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
    try:
        body = yaml.safe_dump(data, sort_keys=False)
    except Exception as exc:  # any type from the dump, and only from the dump: it runs before any file is opened
        raise _ConfigUnreadable("holds a value that cannot be written back") from exc
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=p.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(header)
            fh.write(body)
        os.replace(tmp, str(p))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _section_payload() -> list[dict[str, Any]]:
    return [
        {
            "section_id": s.section_id,
            "label": s.label,
            "glyph": s.glyph,
            "domain": s.domain,
            "description": s.description,
            "fields": [
                {
                    "field_id": f.field_id,
                    "label": f.label,
                    "kind": f.kind,
                    "enum_values": list(f.enum_values),
                    "description": f.description,
                    "hot_reload": f.hot_reload,
                }
                for f in s.fields
            ],
        }
        for s in section_registry.SECTIONS
    ]


@router.get("", dependencies=[Depends(require_crew_scope)])
async def get_config(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return a read-only snapshot of the live config + section registry."""
    raw = runtime.config.model_dump(mode="json")
    secret_present: dict[str, bool] = {}
    redacted = _redact_secrets(raw, secret_present)
    start = getattr(runtime, "_start_time", time.monotonic())
    return {
        "config": redacted,
        "secret_present": secret_present,
        "sections": _section_payload(),
        "domain_counts": domain_counts(),
        "domain_order": list(domain_render_order()),
        "section_count": len(section_registry.SECTIONS),
        "config_path": str(getattr(runtime, "config_path", "") or ""),
        "uptime_seconds": round(time.monotonic() - start, 1),
        "csrf_token": _issue_csrf(),
    }


@router.get("/yaml", dependencies=[Depends(require_crew_scope)])
async def get_config_yaml(runtime: Any = Depends(get_runtime)) -> PlainTextResponse:
    """Return the current ``system.yaml`` text with secrets scrubbed."""
    raw = runtime.config.model_dump(mode="json")
    scrubbed = _scrub_secrets_for_yaml(raw)
    text = yaml.safe_dump(scrubbed, sort_keys=False)
    return PlainTextResponse(text, media_type="text/yaml")


@router.post("", dependencies=[Depends(require_crew_scope)])
async def post_config(req: Request, runtime: Any = Depends(get_runtime)) -> Any:
    """Validate a draft patch, persist it to disk, and report restart-required."""
    csrf = req.headers.get("X-Probos-CSRF", "")
    if not _consume_csrf(csrf):
        return JSONResponse(status_code=403, content={"error": "invalid_csrf"})

    try:
        body = await req.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "invalid_json"})
    patch = body.get("patch") if isinstance(body, dict) else None
    if not isinstance(patch, dict):
        return JSONResponse(status_code=400, content={"error": "patch_required"})

    # AD-1351, AD-1442: refused before the config file is read or written.
    file_only = [
        f"{section}.{name}" for section, name in _FILE_ONLY_FIELDS
        if isinstance(patch.get(section), dict) and name in patch[section]
    ]
    if file_only:
        logger.warning("AD-1351/AD-1442 rejected a patch of %s; set in the config file only.", ", ".join(file_only))
        return JSONResponse(status_code=400, content={"error": "file_only_field", "blocked": file_only})

    # Defense in depth: reject any patch that targets a secret-flagged path.
    patch_paths = _flatten_dot_paths(patch)
    blocked = [p for p in patch_paths if is_secret_field_id(p)]
    if blocked:
        logger.warning(
            "AD-741 rejected secret-field patch (blocked=%s); secrets are "
            "edited via system.yaml or the OAuth vault, not the HXI.",
            sorted(blocked),
        )
        return JSONResponse(
            status_code=400,
            content={"error": "secret_field_readonly", "blocked": sorted(blocked)},
        )

    current = runtime.config.model_dump(mode="python")
    merged = _deep_merge(current, patch)
    try:
        new_cfg = SystemConfig(**merged)
    except ValidationError as e:
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_failed",
                "errors": [
                    {"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]}
                    for err in e.errors()
                ],
            },
        )

    cfg_path = getattr(runtime, "config_path", None)
    if not cfg_path:
        return JSONResponse(status_code=503, content={"error": "config_path_unavailable"})

    # #1414 item 3: merge onto the file as it is now, not onto the config this process booted with, so an
    # edit made since boot (probos setup, a hand edit, an earlier save awaiting restart) is kept and no value
    # the environment set (PROBOS_LLM_URL) is written. No await runs from this read to the write below, so
    # two saves in this process cannot interleave.
    try:
        on_disk = _read_disk_mapping(Path(cfg_path))
    except _ConfigUnreadable as exc:
        logger.warning(
            "AD-741 config save refused (cfg_path=%s): the file is %s; it is unchanged.", cfg_path, exc,
        )
        return JSONResponse(status_code=409, content={"error": "config_unreadable", "reason": str(exc)})
    to_write = _deep_merge(on_disk, patch)
    try:
        SystemConfig.model_validate(to_write)
    except ValidationError as e:
        # loc and type only: a message can quote a value from the file, which may be a secret.
        return JSONResponse(
            status_code=409,
            content={
                "error": "config_invalid",
                "errors": [{"loc": list(err["loc"]), "type": err["type"]} for err in e.errors()],
            },
        )
    except OverflowError as exc:
        # pydantic wraps only ValueError and AssertionError. A float field, or the math.isfinite of
        # budget_awareness_thresholds, raises this for an integer too large for a float, with no loc;
        # load_config raises the same on such a file at boot (#1820).
        logger.warning(
            "AD-741 config save refused (cfg_path=%s): validating the file raised %s; it is unchanged.",
            cfg_path, type(exc).__name__,
        )
        return JSONResponse(
            status_code=409,
            content={"error": "config_invalid", "errors": [{"loc": [], "type": type(exc).__name__}]},
        )

    try:
        _write_yaml_atomic(cfg_path, to_write)
    except OSError as ex:
        logger.error(
            "AD-741 config write failed (cfg_path=%s): %s; "
            "in-memory runtime config unchanged.",
            cfg_path,
            ex,
        )
        return JSONResponse(
            status_code=500,
            content={"error": "write_failed", "detail": str(ex)},
        )
    except _ConfigUnreadable as exc:
        # _write_yaml_atomic raises this only for its dump, which runs before any file is opened. The dump refuses
        # values the merged mapping can hold and load_config accepts: an integer of over 4,300 decimal digits (a YAML
        # hex literal loads) and nesting deeper than the dump's recursion allows (from the file, or from the patch,
        # which JSON nests as deep as it likes). Any other exception from the dump gets the same answer; an exception
        # from a later step is not the dump's and is not answered here.
        logger.warning(
            "AD-741 config save refused (cfg_path=%s): the dump raised %s; the file is unchanged.",
            cfg_path, type(exc.__cause__).__name__,
        )
        return JSONResponse(
            status_code=409, content={"error": "config_unreadable", "reason": str(exc)},
        )

    changed_fields = _diff_paths(current, merged)

    # BF-299: apply hot-reload-eligible fields in-place so trivial boolean
    # toggles (perception.enabled, perception.camera.enabled) don't trigger
    # the restart banner. The runtime mutation happens AFTER the YAML write
    # succeeds so a write failure can't leave runtime and disk diverged.
    hot_reload_paths = {
        f.field_id
        for s in section_registry.SECTIONS
        for f in s.fields
        if f.hot_reload
    }
    restart_required = not (
        changed_fields and all(p in hot_reload_paths for p in changed_fields)
    )
    if not restart_required:
        for dotted in changed_fields:
            parts = dotted.split(".")
            rt_parent: Any = runtime.config
            new_parent: Any = new_cfg
            for p in parts[:-1]:
                rt_parent = getattr(rt_parent, p)
                new_parent = getattr(new_parent, p)
            setattr(rt_parent, parts[-1], getattr(new_parent, parts[-1]))

        # BF-308: perception tuning knobs need a downstream push into the
        # live VisionConsumer's supervisor strategy. The Pydantic mutation
        # alone updates runtime.config but the supervisor instance was
        # constructed at startup with the old values. Forward only the
        # subset of changed paths the consumer cares about.
        _PERCEPTION_LIVE_PUSH = {
            "perception.vision_novelty_threshold",
            "perception.vision_min_interval_seconds",
            "perception.vision_baseline_max_age_seconds",
        }
        if any(p in _PERCEPTION_LIVE_PUSH for p in changed_fields):
            consumer = getattr(runtime, "vision_consumer", None)
            strategy = getattr(consumer, "_supervisor", None)
            strategy = getattr(strategy, "_strategy", None) if strategy is not None else None
            if strategy is not None:
                try:
                    if "perception.vision_novelty_threshold" in changed_fields and hasattr(strategy, "set_novelty_threshold"):
                        strategy.set_novelty_threshold(runtime.config.perception.vision_novelty_threshold)
                    if "perception.vision_min_interval_seconds" in changed_fields and hasattr(strategy, "set_min_interval_seconds"):
                        strategy.set_min_interval_seconds(runtime.config.perception.vision_min_interval_seconds)
                    if "perception.vision_baseline_max_age_seconds" in changed_fields and hasattr(strategy, "set_baseline_max_age_seconds"):
                        strategy.set_baseline_max_age_seconds(runtime.config.perception.vision_baseline_max_age_seconds)
                except Exception:
                    logger.warning(
                        "AD-741/BF-308: perception live-push to VisionConsumer "
                        "supervisor failed; new values written to disk + config "
                        "but in-flight supervisor still has prior values until restart.",
                        exc_info=True,
                    )

    logger.info(
        "AD-741 config write: path=%s changed=%s; restart_required=%s.",
        cfg_path,
        changed_fields,
        restart_required,
    )
    return {"ok": True, "restart_required": restart_required, "changed_fields": changed_fields}
