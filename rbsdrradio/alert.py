"""A dead dongle raised as an RB-01 alert: `POST /alert`.

The bridge already says it, as `sdrradiostatus` 1 and fault bit 1, but only the radio
screen reads those. An alert reaches the pilot wherever the display is, with RB-01's
sound and balloon, and goes into the flight log.

Split as in `publisher.py`: `SdrLossPolicy` decides and is pure and clock-injected, so
the controller owns it; `Alerter` gets the decision to RB-01 and is the only I/O.

**Lost means no samples, not the FAULT state.** A dongle that enumerates but delivers
nothing cycles FAULT, TUNING, LISTENING and FAULT again every few seconds, and every
retune resets the reader's `last_block_at`. Only a block arriving proves the dongle
alive. Lost is a frequency selected and no block for `after_s`. Found again is
blocks arriving without a pause for `after_s`, so a dongle that delivers a few blocks
per retry does not raise and clear the alert on every retry. Switched off (no
frequency, a rejected one, or the bridge gone) there is nothing to report: an active
alert is cleared, and comes back after `after_s` if the dongle is still dead.

**RB-01's side** (`main/managementinterface.go`, `handleAlertPost`):
`{"Type", "Title", "Active"}` raises an alert and answers `{"Id": n}`; `{"Id": n,
"Active": b}` updates it, and a 404 means RB-01 no longer has that Id, after a restart
for example. While lost the update is repeated every `refresh_s`. This keeps the alert's
`TimestampEnd` current (RB-01 defines it as the last time the condition was seen), and
the 404 shows when the alert must be raised again. It is not a keep-alive: it stops
when the dongle is found again, and the daemon's own liveness is still TD2.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable

__all__ = ["Alerter", "SdrLossPolicy", "AlertRejected", "TITLE_MAX"]

log = logging.getLogger("rbsdrradio.alert")

#: RB-01 cuts titles at 128 runes (`ALERT_TITLE_MAX_LEN`). Cut here too, so the log says
#: what the pilot sees.
TITLE_MAX = 128

#: A pause between blocks longer than this means samples are not flowing.
#: Blocks are 256 ms apart at most, and a dual watch hop takes 29 ms.
_FLOW_GAP_S = 1.0


class AlertRejected(Exception):
    """RB-01 refused the alert itself, for example a type its mapping lacks. Retrying
    the same request cannot help."""


class SdrLossPolicy:
    """Whether the dongle counts as lost. Pure and clock-injected."""

    def __init__(self, after_s: float):
        self.after_s = after_s
        self.lost = False
        self._wanted_since: float | None = None
        self._last_sample: float | None = None
        self._flowing_since: float | None = None

    def sample(self, now: float) -> None:
        """A block arrived from the dongle, whatever the state."""
        last = self._last_sample
        if last is None or now - last > _FLOW_GAP_S:
            self._flowing_since = now
        self._last_sample = now

    def update(self, wanted: bool, now: float) -> bool:
        """`wanted`: a frequency is selected, so the dongle should be delivering."""
        if not wanted:
            self._wanted_since = None
            self.lost = False
            return False
        if self._wanted_since is None:
            self._wanted_since = now
        heard = self._last_sample
        silent = now - max(self._wanted_since, heard if heard is not None else -1e18)
        if not self.lost:
            self.lost = silent >= self.after_s
        elif (silent <= _FLOW_GAP_S and self._flowing_since is not None
              and now - self._flowing_since >= self.after_s):
            self.lost = False
        return self.lost


class Alerter:
    """Makes RB-01's alert follow `set()`. `post` sends one JSON body and returns
    RB-01's `{"Id": n}`, or None for a 404, or raises."""

    def __init__(self, cfg_alert: dict, post: Callable[[dict], Awaitable[dict | None]],
                 clock: Callable[[], float] = time.monotonic):
        self.cfg = cfg_alert
        self.post = post
        self.clock = clock
        self.failures = 0
        self.active = False
        self.title = ""
        self.alert_id: int | None = None
        self._refreshed_at = 0.0
        self._rejected = False
        self._wake = asyncio.Event()

    def set(self, active: bool, title: str = "") -> None:
        """Called from the controller on every tick. Changes only wake the sender."""
        if active != self.active:
            self.active = active
            self._rejected = False
            if active:
                self.title = title[:TITLE_MAX]
                log.warning("raising RB-01 alert: %s", self.title)
            else:
                log.info("clearing RB-01 alert")
            self._wake.set()

    async def run(self) -> None:
        backoff = 0.0
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), self._wait_s())
            self._wake.clear()
            try:
                await self._converge()
                backoff = 0.0
            except asyncio.CancelledError:
                raise
            except AlertRejected as e:
                self._rejected = True
                log.error("RB-01 refused the alert, not retrying until it changes: %s", e)
            except Exception as e:                   # noqa: BLE001 - transport agnostic
                self.failures += 1
                if backoff == 0.0:
                    log.warning("alert POST failed: %s", e)
                backoff = min(max(backoff * 2.0, 0.5), 30.0)
                await asyncio.sleep(backoff)
                self._wake.set()

    def _wait_s(self) -> float | None:
        if self.active and self.alert_id is not None:
            return max(0.0, self._refreshed_at + self.cfg["refresh_s"] - self.clock())
        return None

    async def _converge(self) -> None:
        if self._rejected:
            return
        if self.active:
            if self.alert_id is not None:
                if self.clock() - self._refreshed_at < self.cfg["refresh_s"]:
                    return
                if await self._update(True) is not None:
                    return
                log.info("RB-01 no longer has alert %d, raising it again", self.alert_id)
                self.alert_id = None
            answer = await self.post({"Type": self.cfg["type"], "Title": self.title,
                                      "Active": True})
            if answer is None or not isinstance(answer.get("Id"), int):
                raise ConnectionError(f"unexpected answer {answer!r}")
            self.alert_id = answer["Id"]
            self._refreshed_at = self.clock()
        elif self.alert_id is not None:
            await self._update(False)
            self.alert_id = None

    async def _update(self, active: bool) -> dict | None:
        answer = await self.post({"Id": self.alert_id, "Active": active})
        self._refreshed_at = self.clock()
        return answer

    async def finish(self) -> None:
        """At shutdown: a clean stop leaves no alert behind. Best effort."""
        if self.alert_id is None:
            return
        try:
            await self.post({"Id": self.alert_id, "Active": False})
        except Exception as e:                       # noqa: BLE001
            log.debug("final alert POST failed: %s", e)
        self.alert_id = None
