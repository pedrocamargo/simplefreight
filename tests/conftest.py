import pytest
from region import set_skims, write_region

from simplefreight import FreightModel


@pytest.fixture
def make_model(tmp_path):
    """Makes a model of the made-up region, with skims; its arguments change the settings"""

    def make(**changes) -> FreightModel:
        model = FreightModel(write_region(tmp_path, **changes))
        set_skims(model)
        return model

    return make


@pytest.fixture
def reopen(tmp_path):
    """Makes a model of the files of the last one, as a test left them"""

    def reopen() -> FreightModel:
        model = FreightModel(tmp_path / "settings.yml")
        set_skims(model)
        return model

    return reopen


@pytest.fixture
def model(make_model) -> FreightModel:
    return make_model()
