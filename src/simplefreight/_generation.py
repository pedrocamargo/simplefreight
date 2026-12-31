"""The rates by industry and the powers of the size of firms that meet targets by industry and size."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from simplefreight._settings import RECEIVES, Firms, Inputs, Settings, powers

if TYPE_CHECKING:
    from simplefreight._simulation import Day

HOUSEHOLDS = "households"  # in place of an industry, for what they receive
MEASURES = {"vehicles": "vehicles", "vehicle_days": "goes_out", "stops": "firms"}  # and the rates that each moves
MAX_STEP = 2.0  # largest change of a power, or of the log of a rate, in one step of the fit


class RateFit:
    """The targets of a measure by industry or size, and those of the whole that share its rates

    The rate of an industry with a target of its own is free, and those of the others move together if the whole has a
    target. With targets by size, so is the power of that size: that of the industry, or one change for all others. The
    fit scales what the last run gave by what the settings expect of each firm, before and after a change. Where the
    targets can't all be met, it is the most likely, if they are counts: their sum is then met all the same.
    """

    def __init__(self, settings: Settings, inputs: Inputs, targets: pd.DataFrame, sizes: list[str]) -> None:
        self.settings, self.inputs, self.firms = settings, inputs, inputs.firms
        self.measure = targets["measure"].iloc[0]
        self.goal = targets["target"].to_numpy(np.float64)
        self.names = self._names(targets["group"].iloc[0])
        self.sections = [self._section(name) for name in self.names]
        n, industries = len(self.names), [*self.firms.industries, HOUSEHOLDS]
        self.sizes = {of: self.firms.column(of, f"targets.{of}") for of in sizes if targets[of].notna().any()}
        edges = [np.unique(targets[of].dropna()) for of in self.sizes]
        self.shape = (n, len(industries), *(len(first) + 1 for first in edges))
        where = [f"targets: {self.measure} of {group}" for group in targets["group"]]
        # The cells of each target: segments, industries and, of each size, the bands from its fewest to the next
        self.cells = np.zeros((len(targets), *self.shape), bool)
        rate, power = np.full(self.shape[:2], -1), {of: np.full(self.shape[:2], -1) for of in self.sizes}
        self.n, self.alone = 0, set()  # the rates and powers to find, and the industries with targets of their own

        def give(owner: np.ndarray, at: tuple, where: str, alone: bool) -> None:
            if alone and (owner[at] >= 0).any():
                raise ValueError(f"{where}: it changes the same rate as another target")
            owner[at] = np.where(owner[at] < 0, self.n, owner[at])
            self.n += 1

        keys = ["group", "industry"]
        whole = targets["industry"].isna()
        # First those of an industry, then those of a segment, then those of its class: each takes what is left
        order = np.lexsort((targets.index, targets["group"].isin(settings.classes), whole))
        for (group, industry), rows in targets.iloc[order].groupby(keys, sort=False, dropna=False):
            i = targets.index.get_indexer(rows.index)
            alone = isinstance(industry, str)
            if alone and industry not in industries:
                raise ValueError(f"{where[i[0]]}: no firm is of industry {industry!r}")
            self.alone |= {industry} if alone else set()
            who = np.array([industries.index(industry)]) if alone else np.arange(len(industries))
            at = np.ix_([k for k, name in enumerate(self.names) if group in (name, *settings.classes)], who)
            give(rate, at, where[i[0]], alone)
            for v, (of, first) in enumerate(zip(self.sizes, edges, strict=True)):
                banded = rows[of].notna().to_numpy()
                if not banded.any():
                    continue
                self._check_power(of, where[i[0]])
                give(power[of], np.ix_(np.arange(n), np.setdiff1d(who, [len(industries) - 1])), where[i[0]], alone)
                starts = np.sort(rows[of].dropna().unique())
                for j, start in zip(i[banded], rows.loc[banded, of], strict=True):
                    after = starts[starts > start]
                    bands = np.arange(len(first) + 1)
                    inside = bands > np.searchsorted(first, start)
                    if len(after):
                        inside &= bands <= np.searchsorted(first, after[0])
                    picked = [np.arange(size) for size in self.shape[2:]]
                    picked[v] = np.flatnonzero(inside)
                    self.cells[j][np.ix_(at[0].ravel(), who, *picked)] = True
            for j in i[~rows[list(self.sizes)].notna().any(axis=1).to_numpy()] if self.sizes else i:
                self.cells[j][at] = True
        self.cells = self.cells.reshape(len(targets), -1)
        self.where, self.rate, self.power = where, rate, power
        self.n_bands = int(np.prod(self.shape[2:]))
        # By firm, and last for all that aren't firms
        self.industry = np.append(self.firms.industry, [len(industries) - 1]).astype(np.int64)
        band = np.zeros(len(self.firms), np.int64)
        for column, first in zip(self.sizes.values(), edges, strict=True):
            band = band * (len(first) + 1) + np.searchsorted(first, column, side="right")
        self.band = np.append(band, [0])
        self.log = {of: np.append(np.log(np.where(size > 0, size, 1.0)), [0.0]) for of, size in self.sizes.items()}
        self.change = np.zeros(self.n)

    def _names(self, group: str) -> list[str]:
        """The class, or the segments, that the targets of a group move, along with those of the others of its class"""
        segments, where = self.settings.segments, f"targets: {self.measure} of {group}"
        if self.measure == "vehicles":
            return [group]
        if self.measure == "stops":
            if group not in segments or segments[group]["chain"] not in RECEIVES:
                raise ValueError(f"{where}: by industry or size, expected a segment of goods, parcels or orders")
            return [group]
        of = segments[group].get("class") if group in segments else group
        using = [name for name in segments if of in self.settings.classes_of(name)]
        names = [name for name in using if segments[name]["chain"] == "services"]
        if not names or (group not in names and names != using):
            raise ValueError(f"{where}: by industry, expected a segment of services, or a class of these alone")
        return names

    def _section(self, name: str) -> dict:
        """What has the rates"""
        if self.measure == "vehicles":
            return self.settings.classes[name]
        section = self.settings.segments[name]
        return section if self.measure == "vehicle_days" else section[RECEIVES[section["chain"]]]

    def _check_power(self, size: str, where: str) -> None:
        if self.measure == "vehicle_days":
            raise ValueError(f"{where}: the vehicles that go out depend on the industry alone; give those of {size} "
                             "to vehicles")  # fmt: skip
        if size not in powers(self.sections[0]):
            raise ValueError(f"{where}: {self.names[0]} has no power of {size!r}")

    def values(self, day: Day) -> np.ndarray:
        """What the last run gives for each target"""
        if self.measure == "vehicles":
            some = (day.vehicle_class == list(self.settings.classes).index(self.names[0])) & ~day.added
            part, firm = np.zeros(some.sum(), np.int64), day.firm[some]
        else:
            order = {list(self.settings.segments).index(name): k for k, name in enumerate(self.names)}
            of_segment = np.array([order.get(s, -1) for s in range(len(self.settings.segments))])
            if self.measure == "vehicle_days":
                out = np.unique(day.segment.astype(np.int64) * len(day.base) + day.vehicle)
                part, firm = of_segment[out // len(day.base)], day.firm[out % len(day.base)]
            else:  # orders are brought by gig workers, whose tours are of another segment
                of_orders = self.settings.segments[self.names[0]]["chain"] == "on_demand"
                by_trip = day.demand if of_orders else day.segment[day.tour]
                part = np.where((day.kind >= 0) & ~day.pickup, of_segment[by_trip], -1)
                firm = np.where(day.kind == 0, day.customer, -1)
            part, firm = part[part >= 0], firm[part >= 0]
        made = np.bincount(self._cell(part, firm), minlength=self.cells.shape[1]) / self.settings.replications
        # Those of depots and workers, which no rate of the firms moves
        self.others = made.reshape(-1, self.n_bands)[len(self.firms.industries), 0] if self.measure == "vehicles" else 0
        return self.cells @ made

    def _cell(self, part: np.ndarray | int, firm: np.ndarray | int) -> Any:
        """The cell of firms of the segment `part`, or of those that aren't firms, -1"""
        return (part * self.shape[1] + self.industry[firm]) * self.n_bands + self.band[firm]

    def solve(self, value: np.ndarray) -> np.ndarray:
        """The nearest to the targets that the rates and powers can bring the values of the last run to"""
        firms = self.firms
        every = np.arange(len(firms))
        cells, rows, expected, fixed = [], [], [], np.zeros(self.cells.shape[1])
        for k, (name, section) in enumerate(zip(self.names, self.sections, strict=True)):
            row = every
            if self.measure == "vehicle_days":
                of_class = self.settings.segments[name]["class"]
                weight, known = fleet(self.settings, firms, of_class)
                weight = weight + known
                weight *= firms.levels(section["goes_out"], f"segments.{name}.goes_out")[firms.industry]
            elif self.measure == "vehicles":
                weight, known = fleet(self.settings, firms, name)
                fixed += np.bincount(self._cell(k, every), known, len(fixed))
                fixed[self._cell(k, -1)] += self.others
            else:
                weight = np.zeros(len(firms))
                if "firms" in section:
                    weight = firms.weights(section, "firms", f"targets: {name}")
                if HOUSEHOLDS in section:
                    row = np.append(row, [-1])
                    homes = self.inputs.of_households(section[HOUSEHOLDS], f"targets: {name}").sum()
                    weight = np.append(weight, [homes])
            row, weight = row[weight > 0], weight[weight > 0]
            cells.append(self._cell(k, row))
            rows.append(row)
            expected.append(weight)
        cell, weight = np.concatenate(cells), np.concatenate(expected)
        logs = {of: log[np.concatenate(rows)] for of, log in self.log.items()}
        owner = {None: self.rate, **self.power}  # of each cell
        owner = {of: np.repeat(rows.ravel(), self.n_bands) for of, rows in owner.items()}
        change = np.zeros(self.n + 1)  # the last stays 0, for what no target moves
        first = None
        for _ in range(50):
            made = weight * np.exp(change[owner[None][cell]] + sum(change[owner[of][cell]] * logs[of] for of in logs))
            by_cell = {of: np.bincount(cell, made * log, len(fixed)) for of, log in [(None, 1.0), *logs.items()]}
            now = self.cells @ (fixed + by_cell[None])
            first = now if first is None else first
            if (bad := (value <= 0) | (first <= 0)).any():
                raise ValueError(f"{self.where[int(np.argmax(bad))]}: the model gives none by industry or size")
            slope = np.zeros((len(now), self.n + 1))
            for of, size in by_cell.items():
                np.add.at(slope.T, owner[of], (self.cells * size).T)
            fit = value * now / first
            slope, left = slope[:, :-1] * (np.sqrt(fit) / now)[:, None], (self.goal - fit) / np.sqrt(fit)
            step = np.clip(np.linalg.lstsq(slope, left, rcond=1e-9)[0], -MAX_STEP, MAX_STEP)
            change[:-1] += step
            if np.abs(step).max() < 1e-9:
                break
        self.change = change[:-1]
        return value * now / first

    def move(self, size: float) -> None:
        """Change the settings by a part of what the last fit found"""
        change = np.append(self.change * size, [0.0])
        industries = self.firms.industries
        for k, section in enumerate(self.sections):
            rates = section.get(MEASURES[self.measure], {})
            for name in rates:
                rates[name] *= float(np.exp(change[self.rate[k, industries.index(name)]]))
            if self.measure == "stops" and HOUSEHOLDS in section:
                for name in section[HOUSEHOLDS]:
                    section[HOUSEHOLDS][name] *= float(np.exp(change[self.rate[k, -1]]))
            for of, owner in self.power.items():
                add = {name: float(change[owner[k, industries.index(name)]]) for name in rates}
                holder, key = (section, "jobs_power") if of == "jobs" else (section["powers"], of)
                before = holder[key]
                if isinstance(before, dict):
                    before |= {name: max(before.get(name, 0.0) + more, 0.0) for name, more in add.items() if more}
                elif len(set(add.values())) == 1:
                    holder[key] = max(before + next(iter(add.values())), 0.0)
                else:
                    holder[key] = {name: max(before + more, 0.0) for name, more in add.items()}


def fleet(settings: Settings, firms: Firms, name: str) -> tuple[np.ndarray, np.ndarray]:
    """float64 per firm, the vehicles of a class that the rates give it, and those that it is known to have"""
    weight, known = firms.weights(settings.classes[name], "vehicles", f"classes.{name}"), firms.known(name)
    if known is None:
        return weight, np.zeros(len(weight))
    return np.where(np.isnan(known), weight, 0.0), np.nan_to_num(known)
