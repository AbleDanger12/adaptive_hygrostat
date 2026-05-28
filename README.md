# Adaptive Hygrostat for Home Assistant

The **Adaptive Hygrostat** is a custom binary sensor integration for Home Assistant designed specifically for bathroom exhaust fans.

Unlike standard static hygrostats that trigger at a fixed humidity percentage, this integration detects **humidity spikes** (rapid rate of rise) caused by a shower or bath. It automatically establishes and locks a dynamic target baseline relative to the room's conditions right before the spike started, making it work reliably across all seasons without manual adjustment.

## Features

- **Spike Detection:** Triggers only when humidity rises rapidly over a short period.
- **Dynamic Baseline:** Automatically calculates the pre-shower baseline by tracking a rolling window of history.
- **Optional Reference Sensor:** Compares the bathroom sensor directly to a reference sensor (e.g., bedroom or hallway humidity). This provides a weather-proof baseline that automatically adjusts for home-wide shifts.
- **Configurable Baseline Window:** Customize the rolling window duration and update intervals.
- **Safety Timers:** Configure minimum and maximum run timers to safeguard your fan and ensure it dries the room fully without running indefinitely.

---

## Installation

### Method 1: Install via HACS (Recommended)

1. Open **HACS** in your Home Assistant instance.
2. Click the three dots in the top-right corner and select **Custom repositories**.
3. Add the repository:
   - **Repository:** `https://github.com/AbleDanger12/adaptive_hygrostat`
   - **Category:** `Integration`
4. Click **Add**, then find and install **Adaptive Hygrostat**.
5. Restart Home Assistant.

### Method 2: Manual Installation

1. Download the `adaptive_hygrostat` folder from the `custom_components` directory in this repository.
2. Copy it into your Home Assistant's `/config/custom_components/` directory.
3. Restart Home Assistant.

---

## Configuration

Add the platform to your `configuration.yaml` file:

### Example 1: Basic Configuration (No Reference Sensor)
This mimics the original HACS component. It monitors a single sensor and detects spikes relative to the rolling minimum of the last 15 minutes.

```yaml
binary_sensor:
  - platform: adaptive_hygrostat
    name: Bathroom Hygrostat
    sensor: sensor.bathroom_humidity
    delta_trigger: 3.0       # Trigger when humidity rises 3% above baseline
    target_offset: 3.0       # Turn off when humidity drops back to baseline + 3%
    sample_interval: 00:05:00  # Take sample every 5 minutes
    sample_duration: 00:15:00  # Rolling window size (15 minutes = 3 samples)
    min_on_time: 00:05:00    # Run for at least 5 minutes
    max_on_time: 01:00:00    # Safety timeout of 1 hour
```

### Example 2: Reference-Based Configuration (Recommended)
This uses your bedroom or hallway humidity sensor as a real-time, drift-free reference. The baseline automatically shifts with changes in weather or AC usage, preventing false triggers.

```yaml
binary_sensor:
  - platform: adaptive_hygrostat
    name: Bathroom Hygrostat
    sensor: sensor.bathroom_humidity
    reference_sensor: sensor.bedroom_humidity  # Uses bedroom as ambient baseline
    delta_trigger: 5.0       # Trigger when bathroom is 5% wetter than bedroom baseline
    target_offset: 2.0       # Turn off when bathroom drops to bedroom + 2%
    sample_interval: 00:01:00  # Sample every 1 minute for faster response
    sample_duration: 00:10:00  # Rolling window size (10 minutes)
```

---

## Configuration Variables

| Key | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `name` | string | **Required** | The name of the binary sensor. |
| `sensor` | string | **Required** | The entity ID of the humidity sensor to monitor. |
| `attribute` | string | Optional | Sensor attribute containing the humidity value (if not the state). |
| `reference_sensor` | string | Optional | An entity ID of a reference humidity sensor to calculate the baseline. |
| `delta_trigger` | float | `3.0` | The humidity rise percentage above baseline required to trigger. |
| `target_offset` | float | `3.0` | Offset added to baseline to determine the turn-off target. |
| `sample_interval` | time_period | `00:05:00` | Time between sample recordings. |
| `sample_duration` | time_period | `00:15:00` | The length of history tracked to find the lowest sample. |
| `min_on_time` | time_period | `00:00:00` | The minimum duration the sensor remains in an `on` state. |
| `max_on_time` | time_period | `02:00:00` | Safety limit to force the sensor `off` if target is not met. |
| `min_humidity` | float | `0.0` | Minimum absolute humidity required to allow triggers. |
| `unique_id` | string | Optional | Unique ID for UI entity settings. |
