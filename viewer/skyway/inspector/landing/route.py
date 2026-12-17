"""Forward landing walk poses for the web film. Source frames are zero based."""
def eased(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def climb(x):
    return x + min(.56, max(0., (10.946 - x) / 7))


def pose(position, frame):
    if frame >= 256:
        return position
    x, y, z, yaw, pitch = position
    # Roll onto the first tread around a 33 cm bend. Preserve the boarding
    # door starting mark and the cadence and frame numbers of both decks.
    if frame < 97:
        t = min(1., max(0., (y + 2.324) / 2.324))
        bend = max(0., 1 + y / .33) ** 2
        x += .56 * t * (.5 + .5 * t)
    else:
        bend = max(0., 1 - (x - 6.781) / .33) ** 2
        x = climb(x)
    x += .032 * bend
    y -= .083 * bend
    yaw -= .186 * eased((frame - 24) / 46) * eased((115 - frame) / 25)
    pitch += .036 * eased((frame - 81) / 48) * eased((256 - frame) / 27)
    return [x, y, z, yaw, pitch]
