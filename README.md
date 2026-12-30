# FHT 8V Controller für ESPHome & Home Assistant

Dieses Projekt ersetzt die originalen Wandthermostate für **FHT 8V** Heizkörperventile (ELV u. a.) durch eine moderne, lokale Lösung mit **ESPHome** und **Home Assistant**.

## Funktionsweise

Das System besteht aus zwei Komponenten:
1. **ESPHome External Component (`fht_valve`)**: Ein ESP-Mikrocontroller mit passendem Sender (433 MHz) nutzt den `remote_transmitter`, um die Steuerbefehle direkt an die FHT 8V-Ventile zu funken.
2. **Home Assistant Custom Integration (`fht_climate`)**: Ein virtueller Thermostat, der einen beliebigen Temperatursensor in Home Assistant auswertet und die Ventilposition über die ESPHome-Entität regelt.

---

## Voraussetzungen

* Ein ESP-Board (z. B. ESP32 oder ESP8266) mit **ESPHome**
* Ein passendes Funk-Sendemodul
* Ein Temperatursensor pro Raum in Home Assistant (z. B. Zigbee, BLE, DHT22, etc.)
* Home Assistant (empfohlen mit [HACS](https://hacs.xyz/))

---

## Installation

### Teil 1: Home Assistant Integration (`fht_climate`)

#### Methode A: Über HACS (empfohlen)
1. Öffne **HACS** in Home Assistant.
2. Klicke oben rechts auf das Drei-Punkte-Menü und wähle **Benutzerdefinierte Repositories**.
3. Füge die URL dieses Repositories ein: `https://github.com/<dein-username>/<dein-repo>`
4. Wähle als Kategorie **Integration** und klicke auf **Hinzufügen**.
5. Suche nach **FHT 8V Climate Controller** und installiere die Integration.
6. Erweitere die configuration.yaml im Home Assistant-Verzeichnis um Abschnitte für die vorhandenen Thermostatventile (s. example/ha_configuration.yaml)
7. Starte Home Assistant neu.

#### Methode B: Manuelle Installation
1. Lade dieses Repository herunter.
2. Kopiere den Ordner `custom_components/fht_climate` in dein Home Assistant-Verzeichnis `/config/custom_components/`.
3. Erweitere die configuration.yaml im Home Assistant-Verzeichnis um Abschnitte für die vorhandenen Thermostatventile (s. example/ha_configuration.yaml)
4. Starte Home Assistant neu.

---

### Teil 2: ESPHome Komponente (`fht_valve`)

Die ESPHome-Komponente muss **nicht** manuell kopiert werden. Du kannst sie direkt über `external_components` in deine ESPHome-Konfiguration einbinden:

```yaml
external_components:
  - source: github://siwinter/fht8@main
    components: [ fht_valve ]
