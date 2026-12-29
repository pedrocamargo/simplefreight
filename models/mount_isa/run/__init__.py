"""The code of the Mount Isa freight model.

AequilibraE runs the functions that `parameters.yml` lists under `run`, as `project.run["freight_model"]()` or
`aeq -p PROJECT run freight_model`, and passes them the open project and the arguments listed there. Paths are relative
to the project folder. `simplefreight_aequilibrae.py`, beside this file, runs the model: adapt it to your own.
"""

from .simplefreight_aequilibrae import calibrate, freight_model  # noqa: F401, parameters.yml lists them
