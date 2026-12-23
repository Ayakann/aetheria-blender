# AETHERIA: The Three Kingdoms Above the Clouds

A 3D fantasy scene made in Blender: a floating island with three castles, a giant tree, waterfalls and drifting rocks. One click switches the lighting between day, sunset and night.

![Day](renders/day.jpg)

| Sunset | Night |
| --- | --- |
| ![Sunset](renders/sunset.jpg) | ![Night](renders/night.jpg) |

## What's in the scene

- **Golden Citadel**, the Kingdom of the Sun
- **Verdant Keep**, the Kingdom of the Forest
- **Celestial Fortress**, the Kingdom of the Moon
- The central Aether Tree, bridges, waterfalls, clouds and floating islands

## Scripts

The Python scripts in `scripts/` build parts of the scene and control it:

- `aetheria_control_center.py` adds the Day, Sunset and Night buttons to the 3D viewport sidebar
- `castle_forest.py`, `castle_moon.py` and `tree_central.py` build the main structures
- `env_core.py`, `env_sky.py` and `env_veg.py` build the surroundings
- `render_final.py` sets up the cameras and renders with Cycles

The `.blend` file is not included, and the scripts expect the base scene to be open.

## Made with

Blender 5.3, Cycles and Python. The project was developed with help from Claude, connected to Blender through MCP.
