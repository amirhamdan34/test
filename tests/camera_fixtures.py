import math
from camera_geometry import FixtureProfile, LABELS


def fixture(signature=None):
    result = FixtureProfile()
    result.operation['height_enabled'] = False
    a, b, c = (170., 30.), (108., 30.), (170., 151.)
    dx, dy = 62., 121.
    distance = math.hypot(dx, dy)
    along = (123**2-64**2+distance**2)/(2*distance)
    height = math.sqrt(123**2-along**2)
    d = (b[0]+along*dx/distance-height*dy/distance,
         b[1]+along*dy/distance+height*dx/distance)
    for label, point in zip(LABELS, (a, b, c, d)):
        result.record(label, [*point, 100], signature)
    pixels = dict(A=(180., 116.), B=(180., 384.), C=(708., 110.), D=(714., 393.))
    return result, pixels
