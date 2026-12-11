"""Pure helpers for the offline Medieval II screen controller."""
def sample(frame, rect, cols=48, rows=28):
    width, height, pixels = frame
    x1, y1, x2, y2 = rect
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise ValueError("Selection is outside the game window")
    values = []
    for row in range(rows):
        y = y1 + (2 * row + 1) * (y2 - y1) // (2 * rows)
        for col in range(cols):
            x = x1 + (2 * col + 1) * (x2 - x1) // (2 * cols)
            offset = (y * width + x) * 4
            values.extend(pixels[offset:offset+3])
    return values

def similar(a, b, mean_limit=9, fraction_limit=.90, pixel_limit=25):
    if not a or len(a) != len(b) or len(a) % 3:
        return False
    diffs = [abs(x-y) for x,y in zip(a,b)]
    good = sum(max(diffs[i:i+3]) <= pixel_limit for i in range(0,len(diffs),3))
    return sum(diffs)/len(diffs) <= mean_limit and good/(len(diffs)//3) >= fraction_limit

def role_matches(frame, profiles):
    result = []
    for side, profile in profiles.items():
        if side not in ("attacker","defender") or list(frame[:2]) != profile["size"]:
            continue
        if similar(sample(frame, profile["marker_rect"]), profile["marker"]):
            result.append(side)
    return result

def same_battle(frame, profile, identity):
    return list(frame[:2]) == profile["size"] and similar(
        sample(frame, profile["panel_rect"], 64, 40), identity,
        mean_limit=4, fraction_limit=.96, pixel_limit=18)
