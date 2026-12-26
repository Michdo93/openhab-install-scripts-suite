"""Checks the result with the openhab-test-suite."""

from __future__ import annotations

import contextlib
import io

from openhab import Items, OpenHABClient, Rules
from openhab_test_suite import ChannelTester, ItemTester, RuleTester, SitemapTester, ThingTester

from .model import ActiveTest, ItemSpec, RuleSpec
from .openhab_api import OpenHAB, wait_for
from .report import FAIL, OK, WARN, Report


def quiet(function, *args, **kwargs):
    """The test suite prints details that would disturb the report."""
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


class Verifier:
    def __init__(self, client: OpenHABClient, report: Report) -> None:
        self.client, self.report, self.api = client, report, OpenHAB(client)
        self.things, self.items = ThingTester(client), ItemTester(client)
        self.channels, self.sitemaps = ChannelTester(client), SitemapTester(client)
        self.rules = RuleTester(client)

    def check_things(self, uids: list[str], timeout: float) -> None:
        for uid in uids:
            wait_for(lambda uid=uid: self.api.settled(uid), timeout)
            thing = self.api.thing(uid)
            if thing is None:
                self.report.add(FAIL, f"Thing {uid} does not exist")
                continue
            info = thing.get("statusInfo") or {}
            detail = info.get("statusDetail", "NONE")
            reason = info.get("description") or ("" if detail == "NONE" else detail)
            self.report.check(self.things.isThingOnline(uid),
                              f"Thing {uid} is {info.get('status')}", reason)

    def check_items(self, items: list[ItemSpec]) -> None:
        def missing() -> list[str]:
            known = {i["name"] for i in Items(self.client).getItems(fields="name")}
            return [i.name for i in items if i.name not in known]

        wait_for(lambda: not missing(), 15)
        if gone := missing():
            self.report.add(FAIL, f"{len(gone)} Items do not exist", ", ".join(gone))
        wrong = [i.name for i in items if i.name not in gone
                 and not self.items.checkItemIsType(i.name, i.type)]
        if wrong:
            self.report.add(FAIL, f"{len(wrong)} Items have another type", ", ".join(wrong))
        if not gone and not wrong:
            self.report.add(OK, f"{len(items)} Items exist with the right type")

        linked = [i for i in items if i.channel and i.name not in gone]

        def without_link() -> list[str]:
            return [i.name for i in linked
                    if not self.channels.isItemLinkedToChannel(i.name, i.channel)]

        if linked:
            wait_for(lambda: not without_link(), 10)
            unlinked = without_link()
            self.report.check(not unlinked, f"{len(linked) - len(unlinked)} of {len(linked)} "
                              "Items are linked to their channel", ", ".join(unlinked))

        def empty() -> list[str]:
            states = {i["name"]: i["state"] for i in Items(self.client).getItems(
                fields="name,state")}
            return [i.name for i in linked if states.get(i.name) in ("NULL", "UNDEF")]

        wait_for(lambda: not empty(), 10)
        if linked:
            silent = empty()
            self.report.check(not silent, f"{len(linked) - len(silent)} of {len(linked)} "
                              "linked Items have a value", ", ".join(silent), otherwise=WARN)

    def check_sitemap(self, name: str, items: list[str]) -> None:
        if not wait_for(lambda: self.sitemaps.doesSitemapExist(name), 15):
            self.report.add(FAIL, f"Sitemap {name} does not exist")
            return
        absent = [i for i in items if not self.sitemaps.doesSitemapContainItem(name, i)]
        self.report.check(not absent, f"Sitemap {name} shows {len(items) - len(absent)} of "
                          f"{len(items)} Items", ", ".join(absent))

    def check_rules(self, rules: list[RuleSpec]) -> None:
        def find(name: str) -> dict | None:
            return next((r for r in Rules(self.client).getRules() or []
                         if r.get("name") == name), None)

        for spec in rules:
            rule = wait_for(lambda name=spec.name: find(name), 40, 2)
            if rule is None:
                self.report.add(FAIL, f"Rule '{spec.name}' does not exist",
                                "See openhab.log. After installing a script language openHAB "
                                "sometimes needs a restart.")
                continue
            idle = wait_for(lambda uid=rule["uid"]: quiet(self.rules.isRuleIdle, uid), 20)
            self.report.check(bool(idle), f"Rule '{spec.name}' is ready",
                              str((rule.get("status") or {}).get("description") or ""))

    def run_active_tests(self, tests: list[ActiveTest]) -> None:
        """Sends commands. The test suite restores the previous state afterwards."""
        for test in tests:
            kind = self.items.client.get(f"/items/{test.item}")["type"].split(":")[0]
            method = getattr(self.items, f"test{kind}", None)
            if method is None:
                self.report.add(WARN, f"No active test for {kind} Items ({test.item})")
                continue
            passed = quiet(method, test.item, test.command, test.expected or test.command,
                           timeout=10)
            self.report.add(OK if passed else FAIL,
                            f"{test.item} reacts to {test.command}")
