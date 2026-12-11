"""Select a shared time profile without breaking coordinated XY motion."""
KEYS = ('ramp_up_ms', 'ramp_down_ms')


def apply_job_ramps(commands, positions, ramps):
    positions = dict(positions)
    for command in commands:
        coords = ({command['axis']: command['position']} if command['cmd'] == 'abs'
                  else {'X': command['x'], 'Y': command['y']})
        moving = [a for a, target in coords.items() if abs(target - positions[a]) > 1e-9]
        for key in KEYS:
            times = [ramps[a][key] for a in moving]
            # A diagonal uses one shared path speed. A disabled moving axis
            # disables that ramp for the whole segment; stationary axes don't.
            command[key] = 0 if not times or 0 in times else max(times)
        positions.update(coords)
