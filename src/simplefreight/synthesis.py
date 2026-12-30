"""Synthetic firms, the workplaces of a region by zone, industry and jobs, from a business register or a few totals;
other variables of theirs, such as floor area; and the depots of parcel carriers, which follow their parcels instead of
jobs

The sizes of a zone's firms are the nearest, in relative entropy, to those of its area that give the zone its firms and
its jobs: the principle of the synthetic populations without a sample. Within a size band, firms follow the lognormal
distribution that fits the bands, which describes establishments well (Kondo, Lewis and Stella, 2023).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from statistics import NormalDist
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

import simplefreight._engine as _engine
from simplefreight._settings import segment_key
from simplefreight._skims import read_skim

if TYPE_CHECKING:
    from aequilibrae.matrix import AequilibraeMatrix

__all__ = ["synthesise_depots", "synthesise_firms", "synthesise_variable"]

# The sizes that firms are drawn with, 7% apart from 30 jobs; the firms of a zone are then scaled to its jobs
SIZES = np.unique(np.concatenate([np.arange(1, 31), np.geomspace(30, 30_000, 101).round()]))
STEP, SPREAD = 100, 101  # of the keyed draws, apart from those of the tours
# The firms of a zone count from zone_id * ZONE_IDS + 1, so their ids don't depend on the other zones
ZONE_IDS = 10**7
MAX_ZONE_ID = (2**63 - 1) // ZONE_IDS - 1
GOLDEN = (5**0.5 - 1) / 2
NORMAL = NormalDist()

Table = pd.DataFrame | pd.Series


def synthesise_firms(
    jobs: Table | None = None,
    *,
    sizes: Table | None = None,
    firms: Table | None = None,
    known: pd.DataFrame | None = None,
    areas: pd.Series | None = None,
    attraction: Table | None = None,
    seed: int = 0,
) -> pd.DataFrame:
    """The firms of a region, each with its zone, industry and jobs, from the tables that there are

    A firm is a workplace: a company has one in each place where it works. Each table may be for the zones, for larger
    areas or for the whole region, and most may be missing. The least is the jobs of the region, or its firms, with a
    measure to share them among the zones and the sizes of firms in a similar region. The most is a list of all firms.

    Every zone gets exactly its jobs. Where the firms of each zone are known, it gets them too, with sizes as near as
    they can be to those of its area. Elsewhere, the firms of the area take zones by the jobs that are still free
    there, the largest first. A zone with jobs has at least one firm, and a firm at least one job. The draws are evenly
    spaced and keyed by the seed, the industry, and the zone or area.

    Parameters
    ----------
    jobs : DataFrame or Series, optional
        Jobs by industry: a DataFrame with a column per industry and an index named `zone_id` or `area_id`, or a Series
        indexed by industry for the whole region. The zones share those of an area or of the region by `attraction`.
    sizes : DataFrame or Series, optional
        Firms by size, counts or shares, with a column per size band, named by its fewest jobs, from 1; the last band
        has no upper limit. The index is the industry, or (`area_id`, industry). A Series indexed by band is for all
        industries. An area or industry without firms takes the sizes of all. Only the shares are used, so those of
        a similar region do. May be missing if `known` has a column `size`, whose bands are then counted, or all firms.
    firms : DataFrame or Series, optional
        Firms by industry, in the forms of `jobs`, and empty where they aren't known. Without them, there are as many
        as the jobs make at the mean size of `sizes`.
    known : DataFrame, optional
        Real firms, all or some of them, such as the largest: `zone_id`, `industry` and `jobs`, or `size`, the fewest
        jobs of its band, where the jobs aren't known. `jobs` and `firms` include them. They keep their other columns,
        such as a floor area, which are empty for the synthetic ones.
    areas : Series, optional
        The area of each zone, indexed by zone id, for the tables by `area_id`.
    attraction : DataFrame or Series, optional
        How the zones share the jobs of their area or region: any measure by zone id, such as floor area, points of
        interest, all jobs or population; a DataFrame has a column per industry. Zones share evenly where it is 0 in
        all of them. Without it, they share by their firms, if `firms` is by zone.
    seed : int
        Seed of the draws.

    Returns
    -------
    DataFrame
        `firm_id`, `zone_id`, `industry` and `jobs`, by zone, and the other columns of `known`.
    """
    if known is not None and sizes is None and "size" in known:
        sizes = known.groupby(["industry", "size"]).size().unstack(fill_value=0)
    prior = None if sizes is None else _Sizes(sizes)
    parts = [] if known is None else [_real(known, prior, seed)]
    if jobs is not None or firms is not None:
        if prior is None:
            raise ValueError("sizes: needed for the firms that are not in known")
        if prior.by_area is not None and (
            areas is None or not areas.isin(prior.by_area.index.get_level_values(0)).any()
        ):
            raise ValueError("sizes: none of its areas is in areas, the area of each zone")
        tables = {"jobs": jobs, "firms": firms}
        zones = _zones(tables, areas, attraction, known)
        for industry in dict.fromkeys(name for table in tables.values() if table is not None for name in _names(table)):
            real = parts[0][parts[0]["industry"] == industry] if known is not None else None
            zone, size = _others(industry, zones, tables, areas, attraction, prior, real, seed)
            parts.append(pd.DataFrame({"zone_id": zones[zone], "industry": industry, "jobs": size}))
    if not parts:
        raise ValueError("synthesise_firms needs jobs, firms or known")
    result = pd.concat(parts, ignore_index=True).sort_values("zone_id", kind="stable", ignore_index=True)
    if len(result) and not 0 <= result["zone_id"].iloc[0] <= result["zone_id"].iloc[-1] <= MAX_ZONE_ID:
        raise ValueError(f"zone ids go from 0 to {MAX_ZONE_ID:,}")
    number, first = result.groupby("zone_id").cumcount() + 1, ["zone_id", "industry", "jobs"]
    result = result[[*first, *result.columns.difference(first, sort=False)]]
    result.insert(0, "firm_id", result["zone_id"].astype(np.int64) * ZONE_IDS + number)
    return result


def synthesise_variable(
    firms: pd.DataFrame,
    name: str,
    *,
    per_job: pd.Series | Mapping[str, float] | float | None = None,
    totals: Table | None = None,
    power: float = 1.0,
    spread: float = 0.0,
    seed: int = 0,
) -> pd.DataFrame:
    """The firms with another variable that grows with their size, such as floor area, from what is known of it

    A firm gets a value in proportion to `per_job` of its industry times its jobs to `power`. Those of each zone, or
    larger area, are then scaled to its total. Firms with a value in the column `name` keep it, and it counts in the
    totals and means.

    Parameters
    ----------
    firms : DataFrame
        The list of firms, with `firm_id`, `industry`, `jobs` and, if some are known, the column `name`.
    name : str
        The column to make or complete.
    per_job : Series, mapping or float, optional
        The value for each job, by industry, on average over all its firms, such as m² per worker. Without it, only the
        jobs share the totals.
    totals : DataFrame or Series, optional
        The sum over all the firms of each zone or area. The name of its index is a column of `firms`, such as
        `zone_id`. A DataFrame has a column per industry. Where empty or missing, `per_job` decides.
    power : float
        Of the jobs. Below 1, larger firms have less of it for each job.
    spread : float
        How much firms of the same industry and jobs differ: the standard deviation of the logarithm. 0 for not at all.
    seed : int
        Seed of the draws of `spread`, which are keyed by the variable and the firm.

    Returns
    -------
    DataFrame
        A copy of `firms` with the column.
    """
    jobs, industry = firms["jobs"].to_numpy(np.float64), firms["industry"]
    value = jobs**power
    if spread:
        ids, key = firms["firm_id"].to_numpy(np.int64), segment_key(name)
        first, second = (
            _engine.uniforms(_engine.chooser_keys(seed, SPREAD, key, ids, np.full(len(ids), i))) for i in (0, 1)
        )
        value = value * np.exp(spread * np.sqrt(-2 * np.log(1 - first)) * np.cos(2 * np.pi * second))
    known = firms[name].to_numpy(np.float64) if name in firms else np.full(len(firms), np.nan)
    free = np.isnan(known)

    def sums(values: np.ndarray, group: np.ndarray) -> np.ndarray:
        """Of each firm, the sum over its group"""
        return np.bincount(group, values)[group]

    if per_job is not None:
        mean = per_job if isinstance(per_job, (int, float)) else industry.map(per_job).to_numpy(np.float64)
        if np.isnan(mean).any():
            raise ValueError(f"per_job: industry {industry[np.isnan(mean)].iloc[0]} is missing")
        of = pd.factorize(industry)[0]
        value = value * mean * sums(jobs, of) / np.maximum(sums(value, of), 1e-300)
    if totals is not None:
        by, keys = totals.index.name, [totals.index.name]
        if by not in firms:
            raise ValueError(f"totals: the name of the index, {by}, is no column of the firms")
        if isinstance(totals, pd.DataFrame):
            totals, keys = totals.rename_axis(columns="industry").stack(), [by, "industry"]
        group = firms.groupby(keys, sort=False).ngroup().to_numpy()
        total = firms[keys].merge(totals.rename("total"), left_on=keys, right_index=True, how="left")["total"]
        total = total.to_numpy(np.float64)
        left = np.maximum(total - sums(np.where(free, 0.0, known), group), 0)
        scaled = value * left / np.maximum(sums(np.where(free, value, 0.0), group), 1e-300)
        value = np.where(np.isnan(total), value if per_job is not None else np.nan, scaled)
    elif per_job is None:
        raise ValueError("synthesise_variable needs per_job, totals or both")
    value = np.where(free, value, known)
    if np.isnan(value).any():
        raise ValueError(f"totals: missing for {by} {firms[by][np.isnan(value)].iloc[0]}, and there is no per_job")
    return firms.assign(**{name: value})


def synthesise_depots(
    parcels: Table,
    skim: AequilibraeMatrix,
    *,
    number: Mapping[str, int] | pd.Series | None = None,
    known: pd.DataFrame | None = None,
    sites: Collection[int] | None = None,
) -> pd.DataFrame:
    """The depots of parcel carriers and the zones that each serves, from a list of depots or from their number

    The depots of a carrier that aren't known go where the sum over the zones of parcels times the square root of the
    minutes from the nearest depot is least. The nearest depot serves each zone. Nothing is drawn, so there is no seed.

    Parameters
    ----------
    parcels : DataFrame or Series
        The parcels of each zone, or anything in proportion to them, by zone id. A DataFrame has a column per carrier,
        and a Series is for all carriers.
    skim : AequilibraeMatrix
        With the core `time`, in minutes, as for `Skims.set_free_flow`.
    number : mapping or Series, optional
        The number of depots of each carrier, with those in `known`. Without it, there are only these.
    known : DataFrame, optional
        Real depots, all or some of them: `carrier` and `zone_id`.
    sites : collection of int, optional
        The ids of the zones that the other depots may be in, such as those with most industrial jobs. All by default.

    Returns
    -------
    DataFrame
        By zone id, a column per carrier with the id of the zone of the depot that serves it, for the `carriers` of a
        segment of parcels. It is 0 in zones without parcels that no depot has a path to.
    """
    parcels = parcels.sort_index()
    zones = parcels.index.to_numpy(np.int64)
    time = read_skim(skim, "time", zones, 0.5)  # the ratio within zones that the settings have by default

    def positions(ids: Collection[int], name: str) -> np.ndarray:
        found = parcels.index.get_indexer(np.unique(np.asarray(ids)))
        if (found < 0).any():
            raise ValueError(f"{name}: some zone_id isn't in parcels")
        return found.astype(np.int32)

    places = np.arange(len(zones), dtype=np.int32) if sites is None else positions(sites, "sites")
    real = {} if known is None else {name: rows["zone_id"] for name, rows in known.groupby("carrier")}
    wanted = {} if number is None else dict(number.items())
    result = pd.DataFrame(index=pd.Index(zones, name="zone_id"))
    for carrier in parcels.columns if isinstance(parcels, pd.DataFrame) else dict.fromkeys([*wanted, *real]):
        weight = (parcels[carrier] if isinstance(parcels, pd.DataFrame) else parcels).to_numpy(np.float64)
        if not (weight >= 0).all():
            raise ValueError(f"parcels: negative or missing values of {carrier}")
        mine = real.get(carrier, [])
        depots, more = positions(mine, "known"), wanted.get(carrier, len(mine)) - len(mine)
        if len(depots) + more < 1 or not 0 <= more <= len(np.setdiff1d(places, depots)):
            raise ValueError(
                f"number: {carrier} needs a depot, all of its known ones and a site for each of the others"
            )
        depots = np.sort(_engine.locate(time, weight, places, depots, more))
        minutes = time[depots]
        lost = np.isinf(minutes.min(axis=0))
        if (lost & (weight > 0)).any():
            raise ValueError(f"no depot of {carrier} has a path to zone {zones[lost & (weight > 0)][0]}")
        result[carrier] = np.where(lost, 0, zones[depots[minutes.argmin(axis=0)]])
    return result


class _Sizes:
    """The shares of firms by size, on a grid of sizes"""

    def __init__(self, table: Table) -> None:
        self.industries = isinstance(table, pd.DataFrame)
        table = (table if isinstance(table, pd.DataFrame) else table.to_frame().T).sort_index(axis=1).fillna(0)
        self.low = table.columns.to_numpy(np.int64)
        if self.low[0] != 1:
            raise ValueError("sizes: the first band starts at 1 job")
        self.by_area = table if table.index.nlevels == 2 else None
        self.region = table.groupby(level=-1).sum()
        self.total = table.sum().to_numpy(float)
        self.grid = np.union1d(SIZES, self.low)
        self.band = np.searchsorted(self.low, self.grid, "right") - 1
        between = (self.grid[1:] + self.grid[:-1]) / 2
        self.edges = np.log(np.concatenate([[0.5], between, [1.05 * self.grid[-1]]]))
        every = self._lognormal(self.total)
        if every is None:
            raise ValueError("sizes: at least three bands with firms are needed")
        self.shapes: dict[object, np.ndarray] = {None: every}  # by industry, and of all of them

    def _lognormal(self, count: np.ndarray) -> np.ndarray | None:
        """The share of each size in its band, by the lognormal distribution that fits the bands' counts; None if fewer
        than three bands have firms"""
        below = np.cumsum(count)[:-1] / count.sum() if count.any() else np.zeros(0)
        inside = (below > 0) & (below < 1)
        if len(np.unique(below[inside])) < 2:
            return None
        below, limit = below[inside], np.log(self.low[1:][inside] - 0.5)
        normal = np.array([NORMAL.inv_cdf(share) for share in below])
        weight = np.array([NORMAL.pdf(value) for value in normal]) / np.sqrt(below * (1 - below))
        slope, constant = np.polyfit(limit, normal, 1, w=weight)
        share = np.diff([NORMAL.cdf(constant + slope * edge) for edge in self.edges]) + 1e-300
        return share / np.bincount(self.band, share)[self.band]

    def shape(self, industry) -> np.ndarray:
        """The share of each size in its band"""
        if not self.industries:
            return self.shapes[None]
        if industry not in self.shapes:
            if industry not in self.region.index:
                raise ValueError(f"sizes: industry {industry} is missing")
            shape = self._lognormal(self.region.loc[industry].to_numpy(float))
            self.shapes[industry] = self.shapes[None] if shape is None else shape
        return self.shapes[industry]

    def shares(self, industry, area) -> np.ndarray:
        """The share of each size, from the first with firms of the area, the region and all industries"""
        shape, counts = self.shape(industry), [self.total]
        if self.industries:
            counts.insert(0, self.region.loc[industry].to_numpy(float))
        if self.by_area is not None and (area, industry) in self.by_area.index:
            counts.insert(0, self.by_area.loc[(area, industry)].to_numpy(float))
        count = next(count for count in counts if count.any())
        return shape * (count / count.sum())[self.band]


def _uniform(seed: int, industry, ids: np.ndarray) -> np.ndarray:
    """A draw for each zone, or area, of an industry"""
    keys = _engine.chooser_keys(seed, STEP, segment_key(str(industry)), ids, np.zeros(len(ids), np.int64))
    return _engine.uniforms(keys)


def _names(table: Table) -> pd.Index:
    return table.columns if isinstance(table, pd.DataFrame) else table.index


def _level(name: str, table: Table | None) -> str:
    """What a table of jobs or firms is for: zone_id, area_id or region"""
    if not isinstance(table, pd.DataFrame):
        return "region"
    for level in ("zone_id", "area_id"):
        if table.index.name == level:
            return level
    raise ValueError(f"{name}: the index must be named zone_id or area_id")


def _zones(tables: dict[str, Table | None], areas, attraction, known) -> np.ndarray:
    """The ids of all zones, with the checks of the tables"""
    ids = [table.index for table in (areas, attraction) if table is not None]
    if known is not None:
        ids.append(known["zone_id"])
    for name, table in tables.items():
        if table is None:
            continue
        level = _level(name, table)
        if level == "zone_id":
            ids.append(table.index)
        elif level == "area_id":
            if areas is None:
                raise ValueError(f"{name}: a table by area_id needs areas, the area of each zone")
            if len(lost := table.index[table.sum(axis=1) > 0].difference(areas.unique())):
                raise ValueError(f"{name}: areas without zones, such as {', '.join(map(str, lost[:5]))}")
    return np.unique(np.concatenate(ids)).astype(np.int64) if ids else np.zeros(0, np.int64)


def _real(known: pd.DataFrame, prior: _Sizes | None, seed: int) -> pd.DataFrame:
    """The known firms, with jobs for those of which only the band is known"""
    real = known.drop(columns=["firm_id", "jobs", "size"], errors="ignore").reset_index(drop=True)
    size = known["jobs"].to_numpy(float, copy=True) if "jobs" in known else np.full(len(known), np.nan)
    if (missing := np.isnan(size)).any():
        if prior is None or "size" not in known:
            raise ValueError("known: firms without jobs or size")
        low = known["size"].to_numpy()
        if len(strange := np.setdiff1d(low[missing], prior.low)):
            raise ValueError(f"known: no band of sizes starts at {', '.join(map(str, strange[:5]))}")
        for (industry, first), rows in real[missing].groupby([real["industry"], pd.Series(low)]):
            share = np.where(prior.low[prior.band] == first, prior.shape(industry), 0)
            start = _uniform(seed, industry, np.array([-first]))
            along = np.cumsum(share)
            points = (start + np.arange(len(rows)) * GOLDEN) % 1  # spread in every zone too
            size[rows.index] = prior.grid[np.searchsorted(along, points * along[-1], "right")]
    return real.assign(jobs=size.astype(np.int64))


def _others(industry, zones, tables, areas, attraction, prior, real, seed) -> tuple[np.ndarray, np.ndarray]:
    """The firms of an industry that aren't known: the position of their zones and their jobs"""
    levels = {name: _level(name, table) for name, table in tables.items()}
    each, whole = np.arange(len(zones)), np.zeros(len(zones), np.int64)
    area, labels = (whole, ["region"]) if areas is None else pd.factorize(areas.reindex(zones))
    if (area < 0).any():
        raise ValueError(f"areas: no area for zones {', '.join(map(str, zones[area < 0][:5]))}")
    at = {"zone_id": each, "area_id": area, "region": whole}  # the position of each zone in a table's values
    at_real = np.zeros(0, np.int64) if real is None else np.searchsorted(zones, real["zone_id"])
    size_real = np.zeros(0) if real is None else real["jobs"].to_numpy(float)

    def read(name: str, weight: np.ndarray | None = None) -> np.ndarray | None:
        """The values of a table less those of the known firms"""
        table, level = tables[name], levels[name]
        if table is None or industry not in _names(table):
            return None
        rows = zones if level == "zone_id" else labels
        value = np.array([table[industry]]) if level == "region" else table[industry].reindex(rows).to_numpy()
        value = np.maximum(value.astype(float) - np.bincount(at[level][at_real], weight, len(value)), 0)
        return None if np.isnan(value).all() else value

    def share(value: np.ndarray, group: np.ndarray) -> np.ndarray:
        """The values of the groups shared among their zones by the attraction"""
        if attraction is not None:
            measure = attraction[industry] if isinstance(attraction, pd.DataFrame) else attraction
            pull = measure.reindex(zones).fillna(0).to_numpy(float)
        elif count is not None and by_zone:
            pull = np.nan_to_num(count)
        else:
            raise ValueError("attraction: needed for the zones to share jobs or firms that aren't by zone")
        weight = np.where((np.bincount(group, pull) > 0)[group], pull, 1.0)
        return value[group] * weight / np.bincount(group, weight)[group]

    work, count = read("jobs", size_real), read("firms")
    if work is None and count is None:
        return each[:0], each[:0]
    # Firms are made area by area if the firms or the sizes are by area, and all at once otherwise
    by_zone = count is not None and levels["firms"] == "zone_id"
    by_area = areas is not None and (levels["firms"] == "area_id" or prior.by_area is not None)
    group, names = (area, labels) if by_area else (whole, ["region"])
    jobs = None if work is None else np.nan_to_num(work)
    if jobs is not None and levels["jobs"] != "zone_id":
        jobs = share(jobs, at[levels["jobs"]])
    if jobs is None and count is not None and by_area and levels["firms"] == "region":
        count = np.bincount(area, share(count, whole))

    def expected(mean: np.ndarray) -> np.ndarray:
        """Firms by zone, if the table is, or by group, at the mean size where they aren't known"""
        if jobs is None:
            return np.nan_to_num(count)
        guess = jobs / mean[group] if by_zone else np.bincount(group, jobs) / mean
        if count is None:
            return guess
        if len(count) < len(guess):
            return guess * count / max(guess.sum(), 1e-300)
        return np.where(np.isnan(count), guess, count)

    shares = np.array([prior.shares(industry, name) for name in names])
    if len(at_real):  # the known firms leave the sizes of the others
        bands = np.zeros((len(names), len(prior.low)))
        np.add.at(bands, (group[at_real], np.searchsorted(prior.low, size_real, "right") - 1), 1)
        mean = shares @ prior.grid
        total = np.bincount(group, expected(mean)) if by_zone else expected(mean)
        total = total + (
            bands.sum(1) if count is not None else np.bincount(group[at_real], size_real, len(names)) / mean
        )
        had = np.add.reduceat(shares, np.searchsorted(prior.grid, prior.low), axis=1) * total[:, None]
        left = shares * np.divide(np.maximum(had - bands, 0), had, out=np.zeros_like(had), where=had > 0)[:, prior.band]
        some = left.sum(axis=1) > 0
        shares[some] = left[some] / left[some].sum(axis=1, keepdims=True)
    mean = shares @ prior.grid
    number = expected(mean)
    if jobs is None and not by_zone:  # as many jobs as the firms have at their mean size
        jobs = share(number * mean, group)
    if jobs is not None:
        jobs = np.diff(np.floor(np.cumsum(jobs) + 0.5), prepend=0)
    if by_zone:
        return _fitted(number.round(), jobs, group, shares, prior.grid, _uniform(seed, industry, zones))
    start = _uniform(seed, industry, np.array([-1 - segment_key(str(name)) for name in names]))
    return _placed(number.round(), jobs, group, shares, prior.grid, start)


def _fitted(number, jobs, group, shares, grid, start) -> tuple[np.ndarray, np.ndarray]:
    """Firms where their number in each zone is known: the position of the zone and the jobs of each

    The sizes in a zone are those of its group times a factor for each size and exp(theta * size), with theta such that
    the zone has its mean size, and the factors such that the zones of the group have, together, the group's sizes.
    """
    if jobs is None:
        some = number > 0
        rows = shares[group[some]]
    else:
        number = np.where(jobs > 0, np.clip(number, 1, jobs), 0)  # jobs need a firm, and a firm a job
        some = (number > 1) & (jobs > number)  # the sizes of the other firms are known
        rows = _tilted(number, jobs, some, group, shares, grid)
    along = np.cumsum(rows, axis=1)
    along /= along[:, -1:]
    many = number[some].astype(np.int64)
    of = np.repeat(np.arange(len(many)), many)
    points = (np.arange(len(of)) - (np.cumsum(many) - many)[of] + start[some][of]) / many[of]
    spot = np.searchsorted((along + np.arange(len(many))[:, None]).ravel(), points + of, "right")
    drawn = grid[np.minimum(spot - of * len(grid), len(grid) - 1)]
    if jobs is None:
        return np.flatnonzero(some)[of], drawn.astype(np.int64)
    alone = np.flatnonzero((number > 0) & ~some)
    many = number[alone].astype(np.int64)
    zone = np.concatenate([np.flatnonzero(some)[of], np.repeat(alone, many)])
    size = np.concatenate([drawn, np.repeat(jobs[alone] / many, many)])
    order = np.argsort(zone, kind="stable")
    return zone[order], _scaled(zone[order], size[order], jobs)


def _tilted(number, jobs, some, group, shares, grid) -> np.ndarray:
    """The shares of the sizes in the zones `some`, see `_fitted`"""
    groups, mean = len(shares), jobs / np.maximum(number, 1)
    others = (number > 0) & ~some  # with one firm, or with firms of one job
    fixed = np.zeros_like(shares)
    np.add.at(fixed, (group[others], np.searchsorted(grid, mean[others], "right") - 1), number[others])
    total = np.bincount(group, number, groups)
    largest = np.zeros(groups)
    np.maximum.at(largest, group, jobs)
    base = np.log(np.maximum(shares, 1e-12))
    target = _match(base, grid, np.bincount(group, jobs, groups) / np.maximum(total, 1), np.maximum(largest, 1))[0]
    target = np.maximum(target * total[:, None] - fixed, 1e-9)

    order = np.flatnonzero(some)[np.argsort(group[some], kind="stable")]
    if not len(order):
        return np.zeros((0, len(grid)))
    of, first = np.unique(group[order], return_index=True)
    row = np.searchsorted(of, group[order])
    n, mean, top = number[order, None], mean[order], (jobs - number + 1)[order]
    factor, theta = base[of], None
    for _ in range(15):
        fit, theta = _match(factor[row], grid, mean, top, theta)
        got = np.maximum(np.add.reduceat(n * fit, first), 1e-9)
        factor = factor + np.clip(np.log(target[of] / got), -3, 3)
    return _match(factor[row], grid, mean, top, theta)[0][np.argsort(order)]


def _match(logs, grid, mean, top, theta=None) -> tuple[np.ndarray, np.ndarray]:
    """exp(logs + theta * grid) over the sizes up to `top`, as shares in each row, with theta such that the rows have
    the mean sizes `mean`; and theta, found by Newton's method from the one given, or else by bisection"""
    logs = np.where(grid > top[:, None], -np.inf, logs)

    def tilt(logs: np.ndarray, theta: np.ndarray) -> np.ndarray:
        power = logs + theta[:, None] * grid
        power -= power.max(axis=1, keepdims=True)
        np.exp(power, out=power)
        return power / power.sum(axis=1, keepdims=True)

    def solve(logs: np.ndarray, mean: np.ndarray) -> np.ndarray:
        low, high = np.full(len(mean), -50.0), np.full(len(mean), 50.0)
        for _ in range(45):
            theta = (low + high) / 2
            above = tilt(logs, theta) @ grid > mean
            low, high = np.where(above, low, theta), np.where(above, theta, high)
        return (low + high) / 2

    if theta is None:
        theta = solve(logs, mean)
        return tilt(logs, theta), theta
    for _ in range(2):
        share = tilt(logs, theta)
        first = share @ grid
        theta = theta + (mean - first) / np.maximum(share @ grid**2 - first**2, 1e-9)
    share = tilt(logs, theta)
    if (off := np.abs(share @ grid - mean) > 1e-3 * mean).any():
        theta[off] = solve(logs[off], mean[off])
        share[off] = tilt(logs[off], theta[off])
    return share, theta


def _placed(number, jobs, group, shares, grid, start) -> tuple[np.ndarray, np.ndarray]:
    """Firms where only their number in each group of zones is known: the position of the zone and the jobs of each

    The firms of each size, from the largest, are spread over the zones that can hold them, by the jobs still free.
    """
    order = np.argsort(group, kind="stable")
    group, had = group[order], jobs[order]
    first = np.searchsorted(group, np.arange(len(shares)))
    total, largest = np.add.reduceat(had, first), np.maximum.reduceat(had, first)
    number = np.clip(number, np.ceil(total / np.maximum(largest, 1)), total).astype(np.int64)
    rows = _match(np.log(np.maximum(shares, 1e-12)), grid, total / np.maximum(number, 1), np.maximum(largest, 1))[0]
    along = np.cumsum(rows, axis=1)
    of = np.repeat(np.arange(len(number)), number)
    points = (np.arange(len(of)) - (np.cumsum(number) - number)[of] + start[of]) / number[of]
    spot = np.searchsorted((along / along[:, -1:] + np.arange(len(number))[:, None]).ravel(), points + of, "right")
    spot = np.minimum(spot - of * len(grid), len(grid) - 1)
    count = np.bincount(of * len(grid) + spot, minlength=rows.size).reshape(rows.shape)

    free, zone, size = had.copy(), [], []
    for k, s in enumerate(np.flatnonzero(count.any(axis=0))[::-1]):
        room = np.where(free >= grid[s], free, 0)
        for wider in (np.maximum(free, 0), had):  # where no zone can hold the size
            room = np.where((np.add.reduceat(room, first) > 0)[group], room, wider)
        upto = np.cumsum(room)
        before = upto[first] - room[first]
        n = count[:, s]
        of = np.repeat(np.arange(len(n)), n)
        point = (np.arange(len(of)) - (np.cumsum(n) - n)[of] + (start[of] + k * GOLDEN) % 1) / n[of]
        spot = np.searchsorted(upto, before[of] + point * np.add.reduceat(room, first)[of], "right")
        spot = np.minimum(spot, len(had) - 1)
        free -= np.bincount(spot, minlength=len(had)) * grid[s]
        zone.append(spot)
        size.append(np.full(len(spot), grid[s]))
    if not zone:
        return order[:0], order[:0]
    empty = np.flatnonzero((had > 0) & (np.bincount(np.concatenate(zone), minlength=len(had)) == 0))
    at, value = np.concatenate([*zone, empty]), np.concatenate([*size, had[empty]])
    by_zone = np.argsort(at, kind="stable")  # the largest first in each zone
    at, value = at[by_zone], value[by_zone]
    held = np.arange(len(at)) - np.searchsorted(at, at) < had[at]  # no more firms than jobs
    return order[at[held]], _scaled(at[held], value[held], had)


def _scaled(zone: np.ndarray, size: np.ndarray, jobs: np.ndarray) -> np.ndarray:
    """The jobs of firms sorted by zone, scaled so that a zone has exactly its jobs and a firm at least one"""
    more = np.maximum(size - 1, 0) + 1e-9  # beyond the first, and evenly if no firm has more
    left = (jobs - np.bincount(zone, minlength=len(jobs)))[zone]
    more *= left / np.bincount(zone, more, len(jobs))[zone]
    along = np.cumsum(more)
    first = np.searchsorted(zone, zone)
    upto = np.floor(along - (along - more)[first] + 1e-6)
    upto[np.diff(zone, append=-1) != 0] = left[np.diff(zone, append=-1) != 0]  # whatever the rounding of a long sum
    before = np.where(first == np.arange(len(zone)), 0, np.roll(upto, 1))
    return (1 + upto - before).astype(np.int64)
