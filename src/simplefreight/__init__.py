"""Tour-based microsimulation of urban commercial vehicles."""

from importlib.metadata import version

from simplefreight._model import FreightModel

__version__ = version("simplefreight")
__all__ = ["FreightModel"]
