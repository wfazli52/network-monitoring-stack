# DeviceHighTemperature

| Severity | Team | Source | Fires when |
|---|---|---|---|
| critical | dc-ops | CISCO-ENVMON-MIB `ciscoEnvMonTemperatureStatusValue` | sensor > 55°C for 5 minutes |

## What it means
A device sensor (usually the inlet) is reading hot. Inlet temperature reflects the **room/rack
cooling**, not the device itself, so one hot device often means a hot aisle problem that will soon
affect everything in the rack. Sustained high temperature shortens hardware life and eventually
triggers a thermal shutdown.

## First checks
1. Compare with neighbours: *Device Uptime & Health* → Temperature. One device or the whole rack/row?
2. On the device: `show environment all` — fan status, PSU status, all sensor readings.
3. **At the rack (DC tech):**
   - Blanking panels missing? Hot exhaust recirculating to the front?
   - Fans spinning, air filters clean, nothing blocking the intake (cables, boxes)?
   - Device mounted the right way round for the aisle (front-to-back vs back-to-front airflow)?
   - Floor tiles / CRAC unit for the row working? Check the BMS/DCIM temperature map.
4. Check for a recent change: new equipment in the rack increasing heat load.

## Fix / mitigation
- Install blanking panels, clear obstructions, replace a failed fan tray.
- Cooling failure in the row: facilities emergency; consider shutting down non-critical gear.

## Escalation
- Whole row hot or CRAC failure: **facilities on-call immediately**, plus the NOC.
- Single device with failed fan: **dc-ops** ticket + RMA the fan tray.
- Sensor over 65°C or device logging thermal warnings: treat as a P1.
