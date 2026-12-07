"""Shared helper utilities used across templates, routes, and services."""


def format_inr(value, include_decimals=False):
    """Format a numeric amount in Indian Rupees (INR) with Indian digit grouping.

    Indian numbering groups the last three digits together, then groups of two
    (for example: 124999 -> '₹1,24,999', 1234567 -> '₹12,34,567').
    """
    if value is None or value == "":
        return "—"

    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"

    negative = num < 0
    num = abs(num)

    if include_decimals:
        formatted = f"{num:.2f}"
        int_part, dec_part = formatted.split(".")
    else:
        int_part = str(int(round(num)))
        dec_part = ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last_three = int_part[-3:]
        remaining = int_part[:-3]
        pairs = []
        while len(remaining) > 2:
            pairs.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            pairs.append(remaining)
        grouped = ",".join(reversed(pairs)) + "," + last_three

    prefix = "-₹" if negative else "₹"
    if include_decimals:
        return f"{prefix}{grouped}.{dec_part}"
    return f"{prefix}{grouped}"
