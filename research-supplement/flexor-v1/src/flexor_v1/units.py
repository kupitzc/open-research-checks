from __future__ import annotations
from .errors import FlexorError

# dimension, multiplier, affine offset to canonical SI-like unit
UNITS = {
    "1": ("dimensionless", 1., 0.), "m": ("length", 1., 0.),
    "cm": ("length", .01, 0.), "mm": ("length", .001, 0.),
    "km": ("length", 1000., 0.), "s": ("time", 1., 0.),
    "min": ("time", 60., 0.), "h": ("time", 3600., 0.),
    "day": ("time", 86400., 0.), "kg": ("mass", 1., 0.),
    "g": ("mass", .001, 0.), "K": ("temperature", 1., 0.),
    "degC": ("temperature", 1., 273.15), "degF": ("temperature", 5./9., 255.3722222222222),
    "L": ("volume", .001, 0.), "mL": ("volume", .000001, 0.),
    "V": ("voltage", 1., 0.), "mV": ("voltage", .001, 0.),
    "count": ("count", 1., 0.), "m/s": ("velocity", 1., 0.),
}


def unit_info(unit):
    if unit not in UNITS:
        raise FlexorError("unknown_unit", f"Unit {unit!r} has no registered conversion", "unsupported")
    return UNITS[unit]


def convert(value, source, target):
    sd, sm, so = unit_info(source)
    td, tm, to = unit_info(target)
    if sd != td:
        raise FlexorError("incompatible_units", f"Cannot convert {source} ({sd}) to {target} ({td})")
    return (float(value) * sm + so - to) / tm
