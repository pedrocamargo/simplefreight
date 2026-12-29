"""The commercial vehicles of the Toowoomba model from simplefreight, in place of `CommercialVehicles` of vehicles.py.

trial.py puts this file in the `run` folder of a copy of the model.
"""

from pathlib import Path

import numpy as np
from aequilibrae.matrix import AequilibraeMatrix

from simplefreight import FreightModel


class TourVehicles:
    """Has what `OtherVehicles` uses of `CommercialVehicles`: `ends`, by class, and `trips`"""

    def __init__(self, model, settings: Path) -> None:
        self.model, self.freight = model, FreightModel(settings)
        self.ends = list(self.freight.settings.classes)
        if not np.array_equal(model.zone_ids, self.freight.zone_ids):
            raise ValueError(f"{settings}: its zones are not those of the model")
        self.results, self.iteration = settings.parents[1] / "demand_results", 0
        self.freight.skims.set_free_flow(AequilibraeMatrix.from_omx(settings.with_name("free_flow.omx")))

    def trips(self, period: str, minutes: np.ndarray) -> dict[str, np.ndarray]:
        """Vehicles of each class in a period between zones

        Vehicles go from one period to the next, so the whole day is simulated when the first period is asked for, on
        the times of every period at the start of the iteration, as the gravity step has them.
        """
        if period == self.model.periods[0].name:
            for each in self.model.periods:
                self.freight.skims.set_road(each.name, self.model.raw.skims.get_road(each.name))
            self.freight.run()
            self.iteration += 1
            self.freight.write_outputs(self.results, iteration=self.iteration, summary=True)
        matrices = self.freight.trip_matrices(period)
        return {name: np.array(matrices[name]) for name in self.ends}
