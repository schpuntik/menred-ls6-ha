# Menred LS6.2 — Home Assistant integration

Custom integration with a built-in installer (config flow). No ESPHome needed: Home Assistant talks to the
LS6.2 controllers over RS485 through **any TCP ⇄ RS485 gateway** (Modbus TCP→RTU converter, e.g. Waveshare,
Elfin, USR, or a transparent serial bridge).

## Installation
1. Copy `custom_components/menred_ls6` into your HA `config/custom_components/` (or add this repo to HACS as a custom repository) and restart HA.
2. *Settings → Devices & services → Add integration → Menred LS6.2*.
3. **Connection**: gateway IP, port (502) and protocol
   - *Modbus TCP* — the gateway converts to RTU (normal “Modbus TCP to RTU” mode);
   - *RTU over TCP* — transparent serial bridge.
4. **Controller**: enter the **Slave-ID**, a controller name and names for up to **6 rooms** (the LS6.2 has 6 thermostats; leave unused ones empty). The controller is probed before it is accepted.
5. The installer then asks whether to **add another Slave-ID**. Repeat for every LS6.2 on the bus, then choose *Finish*.

Room names are free text you choose; entity IDs are derived from them and can be renamed in HA.

## Entities
Per room (device “<controller> <room>”): `climate` (target temperature, on/off, mode preset auto/manual/temporary/locking, heating action), `sensor` temperature (measured, °C) and max setpoint, `binary_sensor` online / heating / relay.
Per controller: `button` *Sync clock*.

## Clock check
Every day at 03:00 the controller clock (registers 2 = time BCD HHMM, 3 = day BCD) is compared with HA time and rewritten when it deviates by more than 1 minute or the day differs. The *Sync clock* button forces it.
The day register holds the weekday as Mon=0 … Sun=6 (observed on the device: Sunday reads 6; writing 7 showed Monday). Only Sunday has been verified on hardware; check other days (`encode_day` in `protocol.py`).

## Register map used (datasheet)
Loop *n* starts at address `4 + 7·(n−1)`: power (0=on, 1=off), mode, setpoint ×0.1 °C, max setpoint, measured ×0.1 °C, on-line, heating/relay (bit 0x10 heating, bit 0x01 relay). Reads use function 03, writes function 06.

Notes: polling every 60 s by default (configurable in the installer, 10–3600 s; a thermostat does not need more); all controllers share one TCP connection, requests are serialized.
