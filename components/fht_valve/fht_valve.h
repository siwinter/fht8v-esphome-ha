#pragma once

#include <cstdint>
#include "esphome/core/component.h"
#include "esphome/components/api/custom_api_device.h"
#include "esphome/components/number/number.h"
#include "esphome/components/remote_transmitter/remote_transmitter.h"

namespace esphome {
namespace fht_valve {

class FhtValve : public number::Number, public Component, public api::CustomAPIDevice {
 public:

  void set_safetycode(uint8_t c1, uint8_t c2) {
    this->msg_bytes[0] = c1 ;
    this->msg_bytes[1] = c2 ;
//    const uint32_t low_3_bits = static_cast<uint32_t>(hc_high & 0x0007U);
//    this->tx_interval_ms_ =  115010U + (low_3_bits * 500U);
  }

  void set_send_interval_ms(uint32_t interval_ms) { this->tx_interval_ms_ = interval_ms; }
  void set_transmitter(remote_transmitter::RemoteTransmitterComponent *t) { this->transmitter_ = t; }

  void setup() override;
  void loop() override;
  void dump_config() override;

 protected:
  void control(float value) override;
  void transmit_msg() ;

  void descale_valve() ;
  void check_battery() ;

  void start_sync() ;

  remote_transmitter::RemoteTransmitterComponent *transmitter_{nullptr};
//  float target_position_{0.0f};
  bool new_value_{false};
  bool is_starting_{false};
  bool battery_check_{false};
  bool descaling_{false};

  uint8_t valve_position {0} ;

  // buffer for msg to be sent
  uint8_t msg_bytes[6] ;

  uint32_t time_to_msg  ;
  uint32_t last_tx_ms_  ;
  uint32_t tx_interval_ms_ ;
};

} }  // namespaces