from deepdiff import DeepDiff

def compare_dict(old, new):
    diff = DeepDiff(old, new, ignore_order=True)  # Ignore order for lists

    # Extract only meaningful changes
    if diff:
        return diff
    return {}