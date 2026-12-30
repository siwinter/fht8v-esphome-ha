import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import number, remote_transmitter
from esphome.const import CONF_ID

CODEOWNERS = ["@dein-github-handle"]
DEPENDENCIES = ["remote_transmitter"]

CONF_CODE_1 = "c1"
CONF_CODE_2 = "c2"
CONF_SEND_INTERVAL = "send_interval"
CONF_TRANSMITTER_ID = "transmitter_id"

fht_valve_ns = cg.esphome_ns.namespace("fht_valve")
FhtValve = fht_valve_ns.class_("FhtValve", number.Number, cg.Component)
