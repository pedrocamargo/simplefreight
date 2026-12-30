py.extension_module(
    '_engine',
    '_engine.pyx',
    dependencies: [openmp],
    include_directories: include_directories('.'),
    install: true,
    subdir: 'simplefreight',
)

py.install_sources(
    [
        '__init__.py',
        '_calibration.py',
        '_fleets.py',
        '_generation.py',
        '_model.py',
        '_settings.py',
        '_simulation.py',
        '_skims.py',
        'synthesis.py',
    ],
    subdir: 'simplefreight',
)
