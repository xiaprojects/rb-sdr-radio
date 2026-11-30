"""A lost dongle as an RB-01 alert: when it is raised and cleared, and what goes out."""

import asyncio

import pytest

from rbsdrradio.alert import TITLE_MAX, Alerter, AlertRejected, SdrLossPolicy

AFTER = 10.0
CFG = {"url": "http://rb01/alert", "type": 5, "after_s": AFTER, "refresh_s": 30.0}


def run(policy, clock, seconds, wanted=True, samples=False, step=0.1):
    """Ticks at the controller's rate, with or without blocks arriving between them."""
    for _ in range(int(round(seconds / step))):
        clock.advance(step)
        if samples:
            policy.sample(clock())
        policy.update(wanted, clock())
    return policy.lost


# -- policy --------------------------------------------------------------------- #

def test_a_working_dongle_is_never_lost(clock):
    assert run(SdrLossPolicy(AFTER), clock, 60, samples=True) is False


def test_no_samples_for_after_s_is_lost(clock):
    policy = SdrLossPolicy(AFTER)
    assert run(policy, clock, AFTER - 0.2) is False
    assert run(policy, clock, 0.3) is True


def test_silence_counts_from_the_last_block(clock):
    policy = SdrLossPolicy(AFTER)
    run(policy, clock, 30, samples=True)
    assert run(policy, clock, AFTER - 0.2) is False
    assert run(policy, clock, 0.3) is True


def test_nothing_is_lost_while_no_frequency_is_selected(clock):
    assert run(SdrLossPolicy(AFTER), clock, 60, wanted=False) is False


def test_switching_off_clears_and_switching_on_starts_counting_again(clock):
    policy = SdrLossPolicy(AFTER)
    run(policy, clock, AFTER + 1)
    assert run(policy, clock, 0.1, wanted=False) is False
    assert run(policy, clock, AFTER - 0.2) is False
    assert run(policy, clock, 0.3) is True


def test_found_again_only_after_after_s_of_steady_blocks(clock):
    policy = SdrLossPolicy(AFTER)
    run(policy, clock, AFTER + 1)
    assert run(policy, clock, AFTER - 0.2, samples=True) is True
    assert run(policy, clock, 0.3, samples=True) is False


def test_a_dongle_that_delivers_a_little_per_retry_stays_lost(clock):
    """Open works, a few blocks come, then nothing until the next retry 8 s later."""
    policy = SdrLossPolicy(AFTER)
    run(policy, clock, AFTER + 1)
    for _ in range(10):
        assert run(policy, clock, 0.5, samples=True) is True
        assert run(policy, clock, 7.5) is True


# -- sender --------------------------------------------------------------------- #

class Rb01:
    """Answers as `handleAlertPost` does."""

    def __init__(self):
        self.bodies = []
        self.alerts = {}
        self.down = False
        self.mapping_has_type = True

    async def post(self, body):
        self.bodies.append(dict(body))
        if self.down:
            raise ConnectionError("unreachable")
        if "Id" in body:
            if body["Id"] not in self.alerts:
                return None
            self.alerts[body["Id"]] = body["Active"]
            return {"Id": body["Id"]}
        if not self.mapping_has_type:
            raise AlertRejected('{"Error":"Type is not a defined event type"}')
        alert_id = 19064455 + len(self.alerts)
        self.alerts[alert_id] = body["Active"]
        return {"Id": alert_id}


def drive(alerter, steps):
    """Run the sender while `steps` (a coroutine taking the alerter) acts on it."""
    async def main():
        task = asyncio.create_task(alerter.run())
        try:
            await steps(alerter)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    asyncio.run(main())


async def settle():
    for _ in range(20):
        await asyncio.sleep(0)


def test_raises_once_with_the_configured_type_and_clears_by_id():
    rb01 = Rb01()

    async def steps(a):
        a.set(True, "Airband radio lost its SDR: no RTL-SDR device found")
        await settle()
        for _ in range(5):
            a.set(True, "ignored while already raised")
        await settle()
        a.set(False)
        await settle()

    drive(Alerter(CFG, rb01.post), steps)
    assert rb01.bodies == [
        {"Type": 5, "Title": "Airband radio lost its SDR: no RTL-SDR device found",
         "Active": True},
        {"Id": 19064455, "Active": False}]


def test_nothing_goes_out_for_a_healthy_dongle():
    rb01 = Rb01()

    async def steps(a):
        for _ in range(10):
            a.set(False)
        await settle()

    drive(Alerter(CFG, rb01.post), steps)
    assert rb01.bodies == []


def test_the_title_is_cut_where_rb01_cuts_it():
    rb01 = Rb01()

    async def steps(a):
        a.set(True, "x" * 500)
        await settle()

    drive(Alerter(CFG, rb01.post), steps)
    assert len(rb01.bodies[0]["Title"]) == TITLE_MAX


def test_an_unreachable_rb01_is_retried_until_it_answers():
    rb01 = Rb01()
    rb01.down = True

    async def steps(a):
        a.set(True, "lost")
        await settle()
        assert a.alert_id is None and a.failures == 1
        rb01.down = False
        await asyncio.sleep(0.6)

    alerter = Alerter(CFG, rb01.post)
    drive(alerter, steps)
    assert alerter.alert_id is not None
    assert list(rb01.alerts.values()) == [True]


def test_a_refused_type_is_not_retried_until_the_state_changes():
    rb01 = Rb01()
    rb01.mapping_has_type = False

    async def steps(a):
        a.set(True, "lost")
        await asyncio.sleep(0.6)

    drive(Alerter(CFG, rb01.post), steps)
    assert len(rb01.bodies) == 1


def test_while_lost_the_alert_is_refreshed_and_raised_again_after_an_rb01_restart(clock):
    rb01 = Rb01()

    async def steps(a):
        a.set(True, "lost")
        await settle()
        first = a.alert_id
        clock.advance(31.0)
        a._wake.set()
        await settle()
        assert rb01.bodies[-1] == {"Id": first, "Active": True}
        rb01.alerts.clear()                   # RB-01 restarted: the Id is gone
        clock.advance(31.0)
        a._wake.set()
        await settle()
        assert a.alert_id is not None and rb01.bodies[-1]["Type"] == 5

    drive(Alerter(CFG, rb01.post, clock), steps)
    assert [("Type" in b) for b in rb01.bodies] == [True, False, False, True]


def test_finish_clears_a_raised_alert():
    rb01 = Rb01()

    async def steps(a):
        a.set(True, "lost")
        await settle()

    alerter = Alerter(CFG, rb01.post)
    drive(alerter, steps)
    asyncio.run(alerter.finish())
    assert list(rb01.alerts.values()) == [False]


@pytest.mark.parametrize("down", [False, True])
def test_finish_without_an_alert_or_a_bridge_never_raises(down):
    rb01 = Rb01()
    rb01.down = down
    alerter = Alerter(CFG, rb01.post)
    alerter.alert_id = 1 if down else None
    asyncio.run(alerter.finish())
