from stubs.pyscript_builtins import log, state

OUTDOOR_TEMP_ENTITIES = [
    "sensor.home_tempest_temperature",
    "sensor.kdfi_temperature",
    "sensor.pirateweather_temperature",
    "sensor.openweathermap_temperature",
    "sensor.home_temperature"]

def get_temp(entity_id: str) -> float | None:
    """
    Get the temperature reading from the specified entity.

    Args:
        entity_id (str): The entity ID of the temperature sensor.

    Returns:
        float | None: The temperature value if available, otherwise None.
    """
    try:
        return float(state.get(entity_id))
    except (ValueError, TypeError, NameError):
        log.warning(f"{entity_id} has no usable reading.")
        return None

def get_outdoor_temp() -> float | None:
    """
    Get the outdoor temperature from the available sensors.

    Returns:
        float | None: The temperature value if available, otherwise None.
    """
    for entity_id in OUTDOOR_TEMP_ENTITIES:
        temp = get_temp(entity_id)
        if isinstance(temp, (int, float)):
            return float(temp)
    return None

def heat_warning_danger() -> bool:
    """Returns True if the `danger` state attribute of the heat warning sensor is 'Extreme'."""
    _hw = state.get("binary_sensor.heat_warning")
    if _hw is not None:
        return _hw.get("danger") == "Extreme"
    return False

def temp_convert(temp: float, from_unit: str, to_unit: str) -> float:
    """
    Convert temperature between Celsius and Fahrenheit.

    Args:
        temp (float): The temperature value to convert.
        from_unit (str): The unit of the input temperature ('C', 'F', or 'K').
        to_unit (str): The unit to convert to ('C', 'F', or 'K').

    Returns:
        float: The converted temperature value.

    Raises:
        ValueError: If the conversion between the specified units is not supported.
    """
    from_unit = from_unit.upper()
    to_unit = to_unit.upper()
    if from_unit == to_unit:
        return temp
    elif from_unit == "F":
        if to_unit == "C":
            return (temp - 32) * 5 / 9
        elif to_unit == "K":
            return (temp - 32) * 5 / 9 + 273.15
    elif from_unit == "C":
        if to_unit == "F":
            return temp * 9 / 5 + 32
        elif to_unit == "K":
            return temp + 273.15
    elif from_unit == "K":
        if to_unit == "C":
            return temp - 273.15
        elif to_unit == "F":
            return (temp - 273.15) * 9 / 5 + 32
    raise ValueError(f"Unsupported temperature conversion from {from_unit} to {to_unit}")

def pressure_convert(pressure: float, from_unit: str, to_unit: str) -> float:
    """
    Convert pressure between different units.

    Args:
        pressure (float): The pressure value to convert.
        from_unit (str): The unit of the input pressure ('inHg', 'mbar', 'psi').
        to_unit (str): The unit to convert to ('inHg', 'mbar', 'psi').

    Returns:
        float: The converted pressure value.

    Raises:
        ValueError: If the conversion between the specified units is not supported.
    """
    from_unit = from_unit.lower()
    to_unit = to_unit.lower()

    if from_unit == to_unit:
        return pressure
    elif from_unit == "inhg":
        if to_unit == "mbar":
            return pressure * 33.864
        elif to_unit == "psi":
            return pressure / 2.036
    elif from_unit == "mbar":
        if to_unit == "inhg":
            return pressure / 33.864
        elif to_unit == 'psi':
            return (pressure * 14.504) / 1000
    elif from_unit == "psi":
        if to_unit == "inhg":
            return pressure * 2.036
        elif to_unit == "mbar":
            return (pressure / 14.504) * 1000
    raise ValueError(f"Unsupported pressure conversion from {from_unit} to {to_unit}")