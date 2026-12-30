"""The vehicles of the firms, by class and fuel, which of them go out, and when electric ones charge."""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np

import simplefreight._engine as _engine
from simplefreight._settings import Inputs, Settings, segment_key

# Step ids of the keyed draws, along with those of _simulation.py. Never renumber: a changed id changes every draw that
# uses it
FLEET, OWNER, FUEL, FUEL_ZONE, OUT, OUT_ZONE = range(7, 13)
GROWTH, GROWTH_OWNER = 20, 21
OWNER_ZONE, OWNER_BEFORE = 25, 26
GATHER = 5  # the owners that zones need to have, on average, to share out their vehicles without others
APART = (5**0.5 - 1) / 2  # its multiples spread evenly over 0 to 1, once their whole part is left out


@dataclass
class Vehicles:
    """The vehicles of a class, in order of owner: the firm, the depot of parcels or the gig worker"""

    zone: np.ndarray  # int32, where they belong
    firm: np.ndarray  # int64, the row of the firm, -1 for those of others
    household: np.ndarray  # int64, the row of that of a gig worker, -1 for those of others
    person: np.ndarray  # int64, the row of the worker, -1 for those of others or without a list of persons
    carrier: np.ndarray  # int16, the position of the carrier among those of all segments, -1 for firms
    number: np.ndarray  # int64, among those of the owner, from 1
    electric: np.ndarray  # bool
    added: np.ndarray  # bool, those that firms have only because the others were too few

    def and_those_of(self, other: Vehicles) -> Vehicles:
        both = (np.concatenate([getattr(of, field.name) for of in (self, other)]) for field in fields(Vehicles))
        return Vehicles(*both)

    @classmethod
    def of_firms(cls, zone, firm, number, electric, added: bool) -> Vehicles:
        nobody = np.full(len(zone), -1)
        return cls(zone, firm, nobody, nobody, nobody.astype(np.int16), number, electric, np.full(len(zone), added))


def firm_vehicles(settings: Settings, inputs: Inputs, name: str, seed: int) -> Vehicles:
    """The vehicles that the firms have of a class

    Those of a zone, or of a few with too few owners each, are as many as its firms should have together, and a draw
    gives each one an owner: only who has them is left to chance. Firms whose vehicles are known keep them. Those drawn
    for a zone where they are banned all day don't exist, and where only combustion ones are banned they are electric.
    """
    firms, section, key = inputs.firms, settings.classes[name], segment_key(name)
    combustion, both = inputs.rules.all_day[list(settings.classes).index(name)]
    have = np.zeros(len(firms), np.int64)
    if "vehicles" in section:
        weight = firms.weights(section, "vehicles", f"classes.{name}")
        known = firms.known(name)
        if known is not None:
            have = np.nan_to_num(known).astype(np.int64)
            weight = np.where(np.isnan(known), weight, 0.0)
        drawn = np.bincount(_owners(inputs, weight, section["even"], key, seed), minlength=len(firms))
        have = have + np.where(both[firms.zone], 0, drawn)  # so that a ban changes no other zone
    firm = np.repeat(np.arange(len(firms)), have)
    zone, number = firms.zone[firm], numbers(firm)
    keys = _engine.chooser_keys(seed, FUEL, key, firms.ids[firm], number)
    point = evenly(_engine.uniforms(keys), zone, _by_zone(inputs, FUEL_ZONE, key, seed))
    electric = combustion[zone] | (point < _electric_share(settings, inputs, name, firm))
    return Vehicles.of_firms(zone, firm, number, electric, added=False)


def _electric_share(settings: Settings, inputs: Inputs, name: str, firm: np.ndarray) -> np.ndarray | float:
    share = settings.classes[name]["electric"]
    return inputs.firms.column(share, f"classes.{name}.electric")[firm] if isinstance(share, str) else share


def more_vehicles(
    settings: Settings, inputs: Inputs, name: str, vehicles: Vehicles, times: float, seed: int
) -> Vehicles:
    """The vehicles that make those that the firms have of a class so many `times` as many

    Firms get them in proportion to those that they have, known or not, and larger `times` only add to them.
    """
    firms, zones, key = inputs.firms, inputs.zones, segment_key(name)
    have = np.bincount(vehicles.firm[vehicles.firm >= 0], minlength=len(firms))
    expected = (times - 1) * np.bincount(firms.zone, have, len(zones))
    zone = np.repeat(np.arange(len(zones), dtype=np.int32), rounded(expected, _by_zone(inputs, GROWTH, key, seed)))
    keys = _engine.chooser_keys(seed, GROWTH_OWNER, key, zones.ids[zone], numbers(zone))
    weight, alt = have.astype(np.float64), _engine.alt_keys(firms.ids)
    firm = np.sort(_engine.choose_members(keys, zone, firms.first, weight, alt))
    number = have[firm] + numbers(firm)
    draw = _engine.uniforms(_engine.chooser_keys(seed, FUEL, key, firms.ids[firm], number))
    combustion, _ = inputs.rules.all_day[list(settings.classes).index(name)]
    zone = firms.zone[firm]
    electric = combustion[zone] | (draw < _electric_share(settings, inputs, name, firm))
    return Vehicles.of_firms(zone, firm, number, electric, added=True)


def _owners(inputs: Inputs, weight: np.ndarray, even: float, key: int, seed: int) -> np.ndarray:
    """int64, the row of the firm of each vehicle

    A Pólya urn for each group of zones: a vehicle is either a new draw by weight or goes to the owner of an earlier
    one, more often the lower `even` is. On average each firm gets its part all the same. In a large urn, the vehicles
    with an owner of their own are a share even * log(1 + 1 / even) of all. A small one has about half an owner more,
    which `less` takes out.
    """
    firms, zones = inputs.firms, inputs.zones
    expected = np.bincount(firms.zone, weight, len(zones))
    own = np.log1p(1 / even)
    less = 0.5 / ((1 + even) * own - 1)
    group = _groups(expected * even * own)
    order = np.argsort(group, kind="stable")  # the zones by group, of which the first gives its draws to the group
    lead, first = np.unique(group[order], return_index=True)
    total = np.add.reduceat(expected[order], first)
    draw = _by_zone(inputs, FLEET, key, seed)[lead]
    of_group = np.repeat(np.arange(len(lead), dtype=np.int32), rounded(total, draw))
    number = numbers(of_group)
    keys = _engine.chooser_keys(seed, OWNER, key, zones.ids[lead[of_group]], number)
    urn = np.maximum(even * total - less, 1e-9)[of_group]
    new = _engine.uniforms(keys) * (urn + number - 1) < urn
    before = _engine.uniforms(_engine.chooser_keys(seed, OWNER_BEFORE, key, zones.ids[lead[of_group]], number))
    row = np.arange(len(of_group))
    of = np.where(new, row, row - number + 1 + (before * (number - 1)).astype(np.int64))
    while (of != of[of]).any():
        of = of[of]
    where = _engine.chooser_keys(seed, OWNER_ZONE, key, zones.ids[lead[of_group[new]]], number[new])
    alt = _engine.alt_keys(zones.ids[order])
    zone = order[_engine.choose_members(where, of_group[new], np.append(first, len(zones)), expected[order], alt)]
    owner = np.empty(len(of_group), np.int64)
    alt = _engine.alt_keys(firms.ids)
    owner[new] = _engine.choose_members(keys[new], zone.astype(np.int32), firms.first, weight, alt)
    return owner[of]


def _groups(owners: np.ndarray) -> np.ndarray:
    """int64 per zone, the first zone of its group, of those whose `owners` are together at least GATHER

    A zone with fewer joins those next to it in the list, in blocks of 2, 4, 8 and so on, and only those that no
    smaller block could serve. So a change in a zone regroups few others.
    """
    group = np.full(len(owners), -1)
    block = np.arange(len(owners))
    while (left := np.flatnonzero(group < 0)).size:
        enough = (np.bincount(block[left], owners[left]) >= GATHER) | (block[-1] == 0)
        lead = np.full(len(enough), len(owners))
        np.minimum.at(lead, block[left], left)
        done = left[enough[block[left]]]
        group[done] = lead[block[done]]
        block = block // 2
    return group


def out_today(settings: Settings, inputs: Inputs, name: str, vehicles: Vehicles, seed: int) -> dict[str, np.ndarray]:
    """The rows of the vehicles of a class that each of its segments of services takes out, and in "" those left

    Within a zone and industry, the share of the vehicles that go out is that of the settings.
    """
    firms, key = inputs.firms, segment_key(name)
    industry = firms.industry[vehicles.firm]
    keys = _engine.chooser_keys(seed, OUT, key, firms.ids[vehicles.firm], vehicles.number)
    n = len(firms.industries)
    first = _by_zone(inputs, OUT_ZONE, key, seed)[:, None] + APART * np.arange(n)
    point = evenly(_engine.uniforms(keys), vehicles.zone.astype(np.int64) * n + industry, first.ravel() % 1)
    out, below = {}, np.zeros(n)
    for segment, section in settings.segments.items():
        if section["chain"] == "services" and section["class"] == name:
            above = below + firms.levels(section["goes_out"], f"segments.{segment}.goes_out")
            out[segment] = np.flatnonzero((point >= below[industry]) & (point < above[industry]))
            below = above
    out[""] = np.flatnonzero(point >= below[industry])
    return out


def charging(
    km: np.ndarray, zone: np.ndarray, back: np.ndarray, kwh_per_km: float, charger_kw: float, n_zones: int
) -> np.ndarray:
    """float64 (zones, 24) kWh that vehicles take in each clock hour, from when they are back, in minutes, for up to a
    day"""
    hours = np.minimum(km * kwh_per_km / charger_kw, 24.0)
    start = back / 60 % 24
    kwh = np.zeros((n_zones, 24))
    for hour in range(48):
        within = np.minimum(start + hours, hour + 1) - np.maximum(start, hour)
        kwh[:, hour % 24] += np.bincount(zone, charger_kw * np.maximum(within, 0.0), n_zones)
    return kwh


def _by_zone(inputs: Inputs, step: int, key: int, seed: int) -> np.ndarray:
    """float64, a draw for each zone"""
    return _engine.uniforms(_engine.chooser_keys(seed, step, key, inputs.zones.ids))


def rounded(expected: np.ndarray, draw: np.ndarray) -> np.ndarray:
    """int64, numbers up or down to a whole one by a draw each, so that growth only adds to those of before"""
    return np.floor(expected + draw).astype(np.int64)


def evenly(draw: np.ndarray, group: np.ndarray, first: np.ndarray) -> np.ndarray:
    """float64, points at the same distance from one another between 0 and 1 for the members of each group, in the
    order of their draws

    With `first`, by group, the points of n members are (0 + first) / n, (1 + first) / n and so on. A share s of the
    members, those of points below it, is then n s of them, up to one, and a larger share only adds to them.
    """
    order = np.lexsort((draw, group))
    sorted_group = group[order]
    rank = np.empty(len(group), np.int64)
    rank[order] = numbers(sorted_group) - 1
    return (rank + first[group]) / np.bincount(group, minlength=len(first))[group]


def numbers(group: np.ndarray) -> np.ndarray:
    """int64, the number from 1 of each entry among those of its group, of groups in order"""
    return np.arange(len(group)) - np.searchsorted(group, group) + 1
