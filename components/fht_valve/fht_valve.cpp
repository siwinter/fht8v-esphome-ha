#include "fht_valve.h"
#include <cmath>
#include "esphome/core/log.h"

namespace esphome {
namespace fht_valve {

static const char *const TAG = "fht_valve";

void FhtValve::setup() {
  if (this->transmitter_ == nullptr) {
    ESP_LOGE(TAG, "Kein remote_transmitter zugewiesen");
    this->mark_failed();
    return; }
    
  this->register_service(
        &FhtValve::descale_valve,
        "descale_valve" ) ;
    
  this->register_service(
        &FhtValve::check_battery,
        "check_battery" ) ;

  this->last_tx_ms_ = millis() ; 
  start_sync() ;}  

void FhtValve::descale_valve() { this->descaling_ = true ; } 

void FhtValve::check_battery() { this->battery_check_ = true ; }

void FhtValve::loop() {
  const uint32_t now = millis();
  if (now - this->last_tx_ms_ >= this->time_to_msg) {
///    this->last_tx_ms_ = now;
        this->last_tx_ms_ = this->last_tx_ms_  + this->time_to_msg ;
    if (this->is_starting_) {
      this->msg_bytes[4] = this->msg_bytes[4] - 2 ;
      if (this->msg_bytes[4] == 3) {                // this is last sync msg
        this->time_to_msg = 4000 + ((this->msg_bytes[1] % 8) * 500) ; } // interval for first control msg
      if (this->msg_bytes[4] == 1) {
        this->msg_bytes[3] = 0x26 ;
        this->msg_bytes[4] = this->valve_position ;
        this->new_value_ = false ;
        this->is_starting_ = false ; 
        this->time_to_msg = 115000 + ((this->msg_bytes[1] % 8) * 500) ; //interval for normal control msg
    } }
    else {
      if(this->descaling_) {
        this->msg_bytes[3] = 0x2A ;
        this->msg_bytes[4] = this->valve_position ;
        this->descaling_ = false;
        ESP_LOGI(TAG,"descaling") ;
      }
      else {
        if(this->new_value_) {
          this->msg_bytes[3] = 0x26 ;
          this->msg_bytes[4] = this->valve_position ;
          this->new_value_   = false ;
          ESP_LOGI(TAG,"new value") ;
        }
        else this->msg_bytes[3] = 0xA6 ; 
      }
    if (this->battery_check_) {
      this->battery_check_ = true ;
      ESP_LOGI(TAG,"chack battery") ;
    }
  }
  transmit_msg() ; } }
  
void FhtValve::dump_config() {
  LOG_NUMBER("", "FHT Valve", this);
  ESP_LOGCONFIG(TAG, "  Housecode: 0x%02X%02X", this->msg_bytes[0], this->msg_bytes[1]); }

void FhtValve::start_sync() {
  this->msg_bytes[3] = 0x2C ;
  this->msg_bytes[4] = 0xF3 ;
  this->time_to_msg = 1000 ;
  this->is_starting_ = true ;
}

void FhtValve::control(float value) {
  const float clamped = std::fmax(0.0f, std::fmin(100.0f, value));
  const long scaled = std::lround((clamped / 100.0f) * 255.0f);
  this->valve_position = static_cast<uint8_t>(std::clamp<long>(scaled, 0L, 255L));
  this->new_value_   = true ;

  this->publish_state(clamped); 
  ESP_LOGI(TAG,"neue Ventilposition: %f",clamped) ; }

void FhtValve::transmit_msg() {
  if (this->transmitter_ == nullptr)  return;

  // Checksumme bilden
  uint32_t sum = 0x0C;
  for (size_t i = 0; i < 5; ++i) { sum += this->msg_bytes[i]; }
  this->msg_bytes[5] = static_cast<uint8_t>(sum & 0xFFU);

  auto call = this->transmitter_->transmit();
  auto *data = call.get_data();
    
    for (int j = 0; j<2; j++) {
      /* Preambel */
      for (int i= 0 ; i<12 ; i++) {     //preambel
        data->mark(400);
        data->space(400); }
      data->mark(600);
      data->space(600);
      /* Payload */
      for( int i_bytes = 0 ; i_bytes <= 5; i_bytes++ ) { //payload
        uint8_t byte = this->msg_bytes[i_bytes] ;
        int nbr_of_1 = 0;
        for (int i = 7; i >= 0; --i) {
          uint8_t maske = (1 << i); 
          if (byte & maske) {  // Bit ist 1 
            data->mark(600);
            data->space(600) ;
            nbr_of_1 = nbr_of_1 + 1 ; }
          else {               // Bit ist 0 
            data->mark(400);
            data->space(400); } }
        if (nbr_of_1 % 2 == 0) {
          data->mark(400);
          data->space(400);}
        else  {
          data->mark(600);
          data->space(600);} }
      data->mark(400) ;
      data->space(8900) ; }
    call.perform();
    ESP_LOGI(TAG,"msg sent: 0x%02X 0x%02X 0x%02X 0x%02X 0x%02X 0x%02X", msg_bytes[0], msg_bytes[1], msg_bytes[2], msg_bytes[3], msg_bytes[4], msg_bytes[5] ); }

}  }  // namespaces