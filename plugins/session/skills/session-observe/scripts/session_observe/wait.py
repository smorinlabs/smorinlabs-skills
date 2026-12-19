"""Bounded event-driven wait (kqueue on macOS/BSD, stat-poll fallback elsewhere) for quiet periods (O6)."""
from __future__ import annotations

import math
import os
import select
import time
from pathlib import Path
from typing import Any


def wait_for_transcript_activity(
    transcript_paths: list[str],
    *,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    """Wait boundedly until any watched transcript file changes or timeout elapses (CR31, CR32)."""
    if not math.isfinite(timeout_seconds) or timeout_seconds < 0:
        raise ValueError(f"timeout_seconds must be finite and >= 0 (got {timeout_seconds!r})")

    existing = [Path(p) for p in dict.fromkeys(transcript_paths) if p and os.path.isfile(p)]
    start = time.monotonic()
    if not existing:
        # Bounded fallback sleep when no transcript files are bound yet.
        sleep_s = max(0.0, min(timeout_seconds, 1.0))
        if sleep_s > 0:
            time.sleep(sleep_s)
        return {
            "ok": True,
            "mechanism": "no_transcripts",
            "triggered": False,
            "changed_paths": [],
            "elapsed_seconds": round(time.monotonic() - start, 2),
        }

    # Prefer kernel kqueue VNODE watch on macOS/BSD (zero CPU spin).
    # CR32: Only use kqueue if EVERY existing transcript opened cleanly; otherwise fall back to full-set stat_poll!
    if hasattr(select, "kqueue") and hasattr(os, "O_EVTONLY"):
        kq = select.kqueue()
        fds: dict[int, Path] = {}
        events = []
        vflags = (
            select.KQ_NOTE_WRITE
            | select.KQ_NOTE_EXTEND
            | select.KQ_NOTE_RENAME
            | select.KQ_NOTE_DELETE
            | select.KQ_NOTE_ATTRIB
        )
        all_registered = True
        try:
            for p in existing:
                try:
                    fd = os.open(str(p), os.O_EVTONLY)
                except OSError:
                    all_registered = False
                    break
                fds[fd] = p
                events.append(
                    select.kevent(
                        fd,
                        filter=select.KQ_FILTER_VNODE,
                        flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                        fflags=vflags,
                    )
                )
            if all_registered and events:
                fired = kq.control(events, len(events), timeout_seconds)
                changed = [str(fds[ev.ident]) for ev in fired if ev.ident in fds]
                return {
                    "ok": True,
                    "mechanism": "kqueue",
                    "triggered": bool(changed),
                    "changed_paths": changed,
                    "elapsed_seconds": round(time.monotonic() - start, 2),
                }
        finally:
            for fd in fds:
                try:
                    os.close(fd)
                except OSError:
                    pass
            kq.close()

    # Portable stat-polling fallback (Linux / non-kqueue)
    baseline = {}
    for p in existing:
        try:
            st = p.stat()
            baseline[str(p)] = (st.st_mtime_ns, st.st_size)
        except OSError:
            baseline[str(p)] = None

    deadline = start + max(0.0, timeout_seconds)
    while True:
        changed = []
        for p in existing:
            key = str(p)
            try:
                st = p.stat()
                cur = (st.st_mtime_ns, st.st_size)
            except OSError:
                cur = None
            if cur != baseline.get(key):
                changed.append(key)
        if changed:
            return {
                "ok": True,
                "mechanism": "stat_poll",
                "triggered": True,
                "changed_paths": changed,
                "elapsed_seconds": round(time.monotonic() - start, 2),
            }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {
                "ok": True,
                "mechanism": "stat_poll",
                "triggered": False,
                "changed_paths": [],
                "elapsed_seconds": round(time.monotonic() - start, 2),
            }
        time.sleep(min(1.0, remaining))
