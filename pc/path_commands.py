"""Upload each marked stroke before running it; no Z/approach blending."""
def compile_paths(commands):
    result = []
    i = 0
    while i < len(commands):
        c = dict(commands[i])
        if not c.pop('_stroke',False):
            result.append(c)
            i += 1
            continue
        run = []
        while i < len(commands) and commands[i].get('_stroke'):
            run.append(commands[i])
            i += 1
        # Bounded Pico memory. Large strokes stop only at the buffer boundary,
        # never at every tiny chord; all vertices are retained.
        for start in range(0,len(run),512):
            chunk = run[start:start+512]
            ramps = {}
            for key in ('ramp_up_ms','ramp_down_ms'):
                values = [p.get(key,150) for p in chunk]
                ramps[key] = 0 if 0 in values else max(values)
            result.append(dict(cmd='path_begin',count=len(chunk),speed=chunk[0]['speed'],**ramps))
            points = [[p['x'],p['y']] for p in chunk]
            for j in range(0,len(points),8):
                result.append(dict(cmd='path_chunk',points=points[j:j+8]))
            result.append(dict(cmd='path_run'))
    return result
