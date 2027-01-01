"""Presentation-only affine conversions. Samples and histories remain in wire units."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DisplaySpec:
    unit: str
    scale: float = 1.0
    offset: float = 0.0
    decimals: int | None = None

    def convert(self, value):
        return value * self.scale + self.offset

    def inverse(self, value):
        return (value - self.offset) / self.scale


# Keyed by both semantic kind and source unit: unknown/future metadata is untouched.
SI = {
    ("altitude", "m"): DisplaySpec("m", decimals=0),
    ("airspeed", "m/s"): DisplaySpec("m/s", decimals=1),
    ("engine_rpm", "rad/s"): DisplaySpec("rad/s", decimals=2),
    ("temperature", "K"): DisplaySpec("K", decimals=1),
    ("pressure", "Pa"): DisplaySpec("Pa", decimals=0),
    ("fuel_level", "1"): DisplaySpec("1", decimals=3),
    ("accelerometer", "m/s^2"): DisplaySpec("m/s²", decimals=3),
    ("gyroscope", "rad/s"): DisplaySpec("rad/s", decimals=3),
    ("simulation_time", "ns"): DisplaySpec("s", 1e-9, decimals=3),
}
AVIATION = dict(SI)
AVIATION.update({
    ("altitude", "m"): DisplaySpec("ft", 1 / 0.3048, decimals=0),
    ("airspeed", "m/s"): DisplaySpec("kt", 3600 / 1852, decimals=1),
    ("engine_rpm", "rad/s"): DisplaySpec("RPM", 60 / (2 * math.pi), decimals=0),
    ("temperature", "K"): DisplaySpec("°C", offset=-273.15, decimals=1),
    ("pressure", "Pa"): DisplaySpec("inHg", 1 / 3386.389, decimals=2),
    ("fuel_level", "1"): DisplaySpec("%", 100, decimals=1),
    ("gyroscope", "rad/s"): DisplaySpec("deg/s", 180 / math.pi, decimals=3),
})
for kind in ("ias", "tas", "groundspeed", "wind_speed", "headwind", "tailwind", "crosswind", "gust_speed"):
    SI[(kind, "m/s")] = SI[("airspeed", "m/s")]
    AVIATION[(kind, "m/s")] = AVIATION[("airspeed", "m/s")]
SI[("outside_air_temperature", "K")] = SI[("temperature", "K")]
AVIATION[("outside_air_temperature", "K")] = AVIATION[("temperature", "K")]
SI[("wind_direction", "deg")] = AVIATION[("wind_direction", "deg")] = DisplaySpec("deg", decimals=1)
# Explicit setting kind remains distinct from pressure measurements. Raw setting
# uses inHg and a hundredth-inch integer in profile environmental defaults.
SI[("altimeter_setting", "inHg")] = DisplaySpec("inHg", decimals=2)
AVIATION[("altimeter_setting", "inHg")] = DisplaySpec("inHg", decimals=2)
for kind, unit, aviation_unit, scale in (
    ("weight", "kg", "lb", 1 / .45359237),
    ("fuel_capacity", "L", "US gal", 1 / 3.785411784),
    ("fuel_consumption", "L/h", "US gal/h", 1 / 3.785411784),
):
    SI[(kind, unit)] = DisplaySpec(unit, decimals=2)
    AVIATION[(kind, unit)] = DisplaySpec(aviation_unit, scale, decimals=2)
SI[("rated_power", "hp")] = DisplaySpec("kW", .7456998715822702, decimals=2)
AVIATION[("rated_power", "hp")] = DisplaySpec("hp", decimals=2)
SI[("configured_rpm", "RPM")] = DisplaySpec("rad/s", 2 * math.pi / 60, decimals=2)
AVIATION[("configured_rpm", "RPM")] = DisplaySpec("RPM", decimals=0)
SI[("heading", "deg")] = AVIATION[("heading", "deg")] = DisplaySpec("deg true", decimals=1)


class DisplayUnits:
    SYSTEMS = ("SI Engineering Units", "Aviation Units")

    def __init__(self):
        self.system = self.SYSTEMS[0]
        self.precision: int | None = None

    def spec(self, metadata: dict) -> DisplaySpec:
        mapping = AVIATION if self.system == self.SYSTEMS[1] else SI
        return mapping.get((metadata["kind"], metadata["unit"]), DisplaySpec(metadata["unit"]))

    @staticmethod
    def setting_spec(unit: str) -> DisplaySpec:
        if unit == "hPa":
            return DisplaySpec("hPa", 3386.389 / 100, decimals=2)
        return DisplaySpec("inHg", decimals=2)

    def number(self, value, spec: DisplaySpec) -> str:
        if value is None:
            return "—"
        if type(value) is bool:
            return str(value)
        converted = spec.convert(value)
        if not math.isfinite(converted):
            return "—"
        decimals = self.precision if self.precision is not None else spec.decimals
        if decimals is None:
            return f"{converted:.7g}"
        # Avoid an unhelpful minus sign on a value rounded to zero.
        if abs(converted) < .5 * 10 ** -decimals:
            converted = 0.0
        return f"{converted:.{decimals}f}"

    def format(self, value, metadata: dict) -> str:
        spec = self.spec(metadata)
        if isinstance(value, (list, tuple)):
            return "\n".join(f"{axis}  {self.number(component, spec)}" for axis, component in zip("XYZ", value))
        return self.number(value, spec)

    def time(self, nanoseconds: int) -> str:
        # Time always uses three decimals, independent of measurement precision.
        return self.seconds(SI[('simulation_time', 'ns')].convert(nanoseconds))

    @staticmethod
    def seconds(value: float) -> str:
        return f"{value:.3f} s"
