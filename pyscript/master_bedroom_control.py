from climate import AirconCommand, check_aircon_installed, climate_temps
from stubs.pyscript_builtins import (
    event_trigger,
    log,
    service,
    state,
    state_active,
    state_trigger,
    task,
)
from stubs.pyscript_generated import fan, input_boolean, switch
from time_stuff import timer_duration
from weather import heat_warning_danger

CLIMATE_PROTOCOL = "input_boolean.master_bedroom_climate_protocol"
ROOM_TEMP_SENSOR = "sensor.master_bedroom_temperature"
VACATION = "input_boolean.vacation_mode"

DAY_TEMP = "input_number.master_bedroom_daytime_temp"
NIGHT_TEMP = "input_number.master_bedroom_night_temp"
BEDTIME_TEMP = "input_number.master_bedroom_bedtime_temp"

SHOWER_MODE = "input_boolean.shower_mode"
NIGHT_VOLUME = "input_number.master_bedroom_echo_dot_night_volume"
FAN_MODE = "input_select.scheduled_climate_mode_master_bedroom_fan"
AC_MODE = "input_select.scheduled_climate_mode_master_bedroom_aircon"
SLEEPING = "input_boolean.master_bedroom_sleeping"
HOT_DAY = "input_boolean.hot_day"
HEAT_WARNING = "binary_sensor.heat_warning"
SHOWER_COOLDOWN = "timer.shower_mode_cooldown"
EARLY_NIGHT = "binary_sensor.early_night_mode"
MELTDOWN = "input_boolean.meltdown_protocol"
COOLING_ACTIVE = "input_boolean.master_bedroom_cooling_on"
ECHO_DOT_DND = "switch.master_bedroom_echo_dot_do_not_disturb_switch"

AIRCON_ENTITY = "climate.master_bedroom_aircon"
FAN_ENTITY = "fan.master_bedroom_fan"
PEOPLE_AWAKE = ["input_boolean.tony_awake", "input_boolean.tina_awake"]

def day_actions(type: str):
    """Performs actions for a daytime run.
    
    Args:
        type (str): The type of trigger, `auto`, `manual`, `sleep_on`, or `sleep_off`.
    """
    danger = heat_warning_danger()

    if type == "auto":
        switch.turn_off(entity_id=COOLING_ACTIVE)

    if state.get(EARLY_NIGHT) == "off":
        fan.turn_off(entity_id=FAN_ENTITY)
    else:
        if state.get(FAN_MODE) == "Fan":
            fan.turn_on(entity_id=FAN_ENTITY)
        else:
            fan.turn_off(entity_id=FAN_ENTITY)

    if check_aircon_installed(AIRCON_ENTITY):
        aircon = AirconCommand()
        if state.get(EARLY_NIGHT) == "off":
            if danger:
                aircon.temperature = state.get(NIGHT_TEMP)
                aircon.eco_mode = True
                aircon.hvac_mode = "cool"
            elif state.get(HOT_DAY) == "on" or state.get(HEAT_WARNING) == "on":
                aircon.temperature = state.get(DAY_TEMP)
                aircon.eco_mode = True
                aircon.hvac_mode = "cool"
            else:
                aircon.temperature = state.get(NIGHT_TEMP)
                aircon.eco_mode = True
                aircon.hvac_mode = "off"
        elif state.get(EARLY_NIGHT) == "on":
            if state.get(AC_MODE) == "AC":
                aircon.hvac_mode = "cool"
            elif state.get(AC_MODE) == "fan":
                aircon.hvac_mode = "fan_only"
            else:
                aircon.hvac_mode = "off"

            aircon.temperature = state.get(BEDTIME_TEMP) if danger else state.get(NIGHT_TEMP)
            aircon.eco_mode = False if state.get(HOT_DAY) == "on" else True

        try:
            aircon.send(climate_entity=AIRCON_ENTITY)
        except Exception as e:
            log.error(f"Failed to send aircon command: {e}")

def night_actions(type: str):
    """Performs actions for a nighttime run.
    
    Args:
        type (str): The type of trigger, `auto`, `manual`, `sleep_on`, or `sleep_off`.
    """
    danger = heat_warning_danger()

    if type == "auto":
        switch.turn_on(entity_id=COOLING_ACTIVE)

    if type == "sleep_off":
        fan.turn_off(entity_id=FAN_ENTITY)
    else:
        fan.turn_on(entity_id=FAN_ENTITY)

    if check_aircon_installed(AIRCON_ENTITY):
        aircon = AirconCommand()
        if type == "sleep_off":
            aircon.temperature = state.get(DAY_TEMP)
        elif danger:
            aircon.temperature = state.get(BEDTIME_TEMP)
        else:
            aircon.temperature = state.get(NIGHT_TEMP)

        if state.get(AC_MODE) == "AC":
            aircon.hvac_mode = "cool"
        elif state.get(AC_MODE) == "fan":
            aircon.hvac_mode = "fan_only"
        else:
            aircon.hvac_mode = "off"

        aircon.eco_mode = False if state.get(SLEEPING) == "on" else True

        try:
            aircon.send(climate_entity=AIRCON_ENTITY)
        except Exception as e:
            log.error(f"Failed to send aircon command: {e}")

def bedtime_actions():
    """Performs actions for bedtime.

    Args:
        type (str): The type of trigger, `auto`, `manual`, `sleep_on`, or `sleep_off`.
    """

    input_boolean.turn_off(entity_id=PEOPLE_AWAKE)

    if state.get(FAN_MODE) == "Fan":
        fan.turn_on(entity_id=FAN_ENTITY)
    else:
        fan.turn_off(entity_id=FAN_ENTITY)

    if check_aircon_installed(AIRCON_ENTITY):
        temperature = state.get(BEDTIME_TEMP)
        aircon = AirconCommand(temperature=temperature, eco_mode=False)
        if state.get(AC_MODE) == "AC":
            aircon.hvac_mode = "cool"
            aircon.display = False
        elif state.get(AC_MODE) == "fan":
            aircon.hvac_mode = "fan_only"
            aircon.display = False
        else:
            aircon.hvac_mode = "off"
        try:
            aircon.send(climate_entity=AIRCON_ENTITY)
        except Exception as e:
            log.error(f"Failed to send aircon command: {e}")

def processing(type: str, action: str | None = None):
    ac = check_aircon_installed(AIRCON_ENTITY)
    if (type == "auto"
        and state.get(CLIMATE_PROTOCOL) == "on"
        and state.get(MELTDOWN) == "off"
        and state.get(VACATION) == "off"):
        if state.get(SLEEPING) == "on" and action != "mrbedroom-wakeup":
            log.warning("Skipping action because sleeping is on and action is not 'mrbedroom-wakeup'")
            return
        if action == "mrbedroom-cooling" and ac:
            night_actions(type)
        elif action == "mrbedroom-bedtime":
            bedtime_actions()
        elif action == "mrbedroom-fan":
            if state.get(FAN_MODE) == "Fan":
                fan.turn_on(entity_id=FAN_ENTITY)
            else:
                fan.turn_off(entity_id=FAN_ENTITY)
        elif action == "mrbedroom-wakeup":
            input_boolean.turn_on(entity_id=PEOPLE_AWAKE)
            #TODO: Implement wakeup bypasses such as on line 382 of the original JavaScript