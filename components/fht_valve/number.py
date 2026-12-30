import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import number, remote_transmitter
from esphome.const import CONF_ID, UNIT_PERCENT

from . import (
    CONF_CODE_1,
    CONF_CODE_2,
    CONF_SEND_INTERVAL,
    CONF_TRANSMITTER_ID,
    FhtValve,
)

DEPENDENCIES = ["remote_transmitter","api"]

CONFIG_SCHEMA = (
    number.number_schema(
        FhtValve,
        unit_of_measurement=UNIT_PERCENT,
    )
    .extend(
        {
            cv.Required(CONF_CODE_1): cv.int_range(min=0, max=99),
            cv.Required(CONF_CODE_2): cv.int_range(min=0, max=99),
#            cv.Required(CONF_SEND_INTERVAL): cv.positive_time_period_milliseconds,
            cv.GenerateID(CONF_TRANSMITTER_ID): cv.use_id( remote_transmitter.RemoteTransmitterComponent ),
        }
    )
    .extend(cv.COMPONENT_SCHEMA)
)


async def to_code(config):
    var = await number.new_number(
        config,
        min_value=0.0,
        max_value=100.0,
        step=1.0,
    )
    await cg.register_component(var, config)

    code1 = config[CONF_CODE_1]
    code2 = config[CONF_CODE_2]
    cg.add(var.set_safetycode(code1, code2))

#    cg.add(var.set_send_interval_ms(config[CONF_SEND_INTERVAL].total_milliseconds))

    transmitter = await cg.get_variable(config[CONF_TRANSMITTER_ID])
    cg.add(var.set_transmitter(transmitter))