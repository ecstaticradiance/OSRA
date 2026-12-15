from core.sensor.base import Sensor, Fact
from core.sensor.regex_sensor import RegexSensor
from core.sensor.db_sensor import DBSensor
from core.sensor.llm_sensor import LLMSensor

SENSORS = {
    "regex": RegexSensor,
    "db": DBSensor,
    "llm": LLMSensor,
}


def get_sensor(name: str = "llm") -> Sensor:
    cls = SENSORS.get(name)
    if cls is None:
        raise ValueError(f"Unknown sensor: {name}. Available: {list(SENSORS)}")
    return cls()
