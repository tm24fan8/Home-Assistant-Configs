from stubs.pyscript_builtins import state, log, task
from stubs.pyscript_generated import climate, switch
from weather import get_temp, get_outdoor_temp

INSTALLED_AIRCON_CHECKS = {
    "climate.master_bedroom_aircon": "input_boolean.master_bedroom_aircon_installed",
    "climate.emma_bedroom_aircon": "input_boolean.emma_bedroom_aircon_installed"
}

def climate_temps(room_temp_sensor: str) -> tuple[float | None, float | None]:
    """
    Get the outdoor and room temperatures for climate control.

    Args:
        room_temp_sensor (str): The entity ID of the room temperature sensor.

    Returns:
        tuple[float | None, float | None]: The outdoor and room temperatures.
    """
    outdoor_temp = get_outdoor_temp()
    room_temp = get_temp(room_temp_sensor)
    return outdoor_temp, room_temp

def check_aircon_installed(climate_entity: str) -> bool:
    """Check if the aircon is installed for the given climate entity.

    Args:
        climate_entity (str): The entity ID of the climate device.

    Returns:
        bool: True if the aircon is installed, False otherwise.
    """
    entity_id = INSTALLED_AIRCON_CHECKS.get(climate_entity)
    if entity_id is None:
        log.error(f"No aircon check defined for {climate_entity}")
        return False
    return state.get(entity_id) == "on"

class AirconCommand:
    """Represents a command to be sent to an air conditioning unit.
    
    Attributes:
        display (bool): Whether the display screen on the climate entity should be on.
        hvac_mode (str | None): The HVAC mode to set.
        temperature (float | None): The target temperature.
        fan_speed (str): The fan speed to set.
        eco_mode (bool): Whether to enable eco mode.
    """
    def __init__(self,
                    display: bool = True,
                    hvac_mode: str | None = None,
                    temperature: float | None = None,
                    fan_speed: str = "auto",
                    eco_mode: bool = False):
        self.display = display
        self.hvac_mode = hvac_mode
        self.temperature = temperature
        self.fan_speed = fan_speed
        self.eco_mode = eco_mode

    def __repr__(self) -> str:
        return f"AirconCommand(display={self.display}, hvac_mode={self.hvac_mode}, temperature={self.temperature}, fan_speed={self.fan_speed}, eco_mode={self.eco_mode})"

    def send(self, climate_entity):
        """Send the command to the specified climate entity.
        
        Args:
            climate_entity (str): The entity ID of the climate device to control.
        """
        display_entity = f"switch.{climate_entity.split('.')[1]}_display"
        switch.turn_on(entity_id=display_entity) if self.display else switch.turn_off(entity_id=display_entity)
        task.sleep(1)
        if self.hvac_mode is not None:
            climate.set_hvac_mode(entity_id=climate_entity, hvac_mode=self.hvac_mode)
            task.sleep(1)
        if self.temperature is not None:
            climate.set_temperature(entity_id=climate_entity, temperature=self.temperature)
            task.sleep(1)
        climate.set_fan_mode(entity_id=climate_entity, fan_mode=self.fan_speed)
        task.sleep(1)
        climate.set_preset_mode(entity_id=climate_entity, preset_mode="eco" if self.eco_mode else "none")