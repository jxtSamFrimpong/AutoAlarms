"""The installed package carries what it needs at runtime."""

from importlib.resources import files

import autoalarms


def test_version_is_set():
    assert autoalarms.__version__


def test_schemas_ship_with_the_package():
    names = {p.name for p in files("autoalarms").joinpath("schemas").iterdir()}
    assert {"autoalarms.schema.json", "rds.schema.json"} <= names
