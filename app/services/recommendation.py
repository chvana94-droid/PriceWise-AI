"""Transparent rule-based Smart Buying Recommendation engine.

Uses real ML 7/15/30-day predictions, historical price statistics, confidence
levels, and recent 7-day / 30-day price trends to output one of four clear
recommendations plus the exact numbers and rules that triggered.
"""

from app.utils import format_inr


# Named decision thresholds (documented for easy explanation in viva/demo)
INCREASE_ALERT_PCT = 3.0       # Forecast >= 3.0% higher within 30 days -> PRICE MAY INCREASE
DROP_WAIT_PCT = 4.0            # Best forecast >= 4.0% lower than current -> WAIT FOR PRICE DROP
NEAR_HIST_MIN_PCT = 5.0        # Within 5.0% above historical minimum -> GOOD DEAL
BELOW_HIST_AVG_PCT = 10.0      # At least 10.0% below historical average -> GOOD DEAL

CONFIDENCE_RANKS = {"Low": 1, "Medium": 2, "High": 3}
MIN_CONFIDENCE_FOR_FORECAST_RULE = "Medium"

RECOMMENDATION_STYLES = {
    "BUY NOW": {"badge_class": "badge-ml", "icon": "bi-bag-check-fill"},
    "WAIT FOR PRICE DROP": {"badge_class": "badge-drop", "icon": "bi-clock-history"},
    "GOOD DEAL": {"badge_class": "badge-good", "icon": "bi-tag-fill"},
    "PRICE MAY INCREASE": {"badge_class": "badge-up", "icon": "bi-graph-up-arrow"},
}

DISCLAIMER_TEXT = "Forecasts are estimates and not guarantees."


def _confidence_at_least(confidence_level: str, minimum: str = MIN_CONFIDENCE_FOR_FORECAST_RULE) -> bool:
    """Return True if confidence_level meets or exceeds minimum rank."""
    return CONFIDENCE_RANKS.get(confidence_level, 1) >= CONFIDENCE_RANKS.get(minimum, 2)


def evaluate_recommendation(
    current_price: float,
    hist_min: float,
    hist_avg: float,
    pred_7d: float | None,
    pred_15d: float | None,
    pred_30d: float | None,
    confidence_level: str = "Medium",
    trend_7d_pct: float = 0.0,
    trend_30d_pct: float = 0.0,
) -> dict:
    """Evaluate transparent buying rules in priority order and return recommendation details."""
    current = float(current_price or 0.0)
    h_min = float(hist_min or current)
    h_avg = float(hist_avg or current)

    horizon_preds = {
        h: float(val)
        for h, val in ((7, pred_7d), (15, pred_15d), (30, pred_30d))
        if val is not None and float(val) > 0
    }

    triggered_rules = []
    has_confident_forecast = bool(horizon_preds) and _confidence_at_least(confidence_level)

    if horizon_preds and current > 0:
        best_h, best_pred = min(horizon_preds.items(), key=lambda kv: kv[1])
        high_h, high_pred = max(horizon_preds.items(), key=lambda kv: kv[1])
        best_drop_pct = round(((current - best_pred) / current) * 100.0, 1)
        max_increase_pct = round(((high_pred - current) / current) * 100.0, 1)
        forecast_savings_inr = round(max(0.0, current - best_pred), 2)
    else:
        best_h, best_pred = None, current
        high_h, high_pred = None, current
        best_drop_pct = 0.0
        max_increase_pct = 0.0
        forecast_savings_inr = 0.0

    pct_above_min = round(((current - h_min) / h_min) * 100.0, 1) if h_min > 0 else 0.0
    pct_below_avg = round(((h_avg - current) / h_avg) * 100.0, 1) if h_avg > 0 else 0.0
    vs_avg_savings_inr = round(max(0.0, h_avg - current), 2)

    # Rule 1: Predicted price may increase >= 3% with Medium/High confidence
    if has_confident_forecast and max_increase_pct >= INCREASE_ALERT_PCT:
        label = "PRICE MAY INCREASE"
        explanation = (
            f"ML forecast estimates the price may rise by about {max_increase_pct:.1f}% "
            f"to {format_inr(high_pred)} within {high_h} days ({confidence_level} confidence)."
        )
        expected_savings = vs_avg_savings_inr
        triggered_rules.append(
            f"Rule 1 matched: {high_h}-day forecast {format_inr(high_pred)} is "
            f"+{max_increase_pct:.1f}% above current {format_inr(current)} "
            f"(threshold ≥ {INCREASE_ALERT_PCT:.1f}%) with {confidence_level} confidence."
        )

    # Rule 2: Best forecast price >= 4% lower with Medium/High confidence
    elif has_confident_forecast and best_drop_pct >= DROP_WAIT_PCT:
        label = "WAIT FOR PRICE DROP"
        explanation = (
            f"Waiting could save roughly {format_inr(forecast_savings_inr)} ({best_drop_pct:.1f}%): "
            f"the {best_h}-day ML forecast is {format_inr(best_pred)} ({confidence_level} confidence)."
        )
        expected_savings = forecast_savings_inr
        triggered_rules.append(
            f"Rule 2 matched: {best_h}-day forecast {format_inr(best_pred)} is "
            f"{best_drop_pct:.1f}% lower than current {format_inr(current)} "
            f"(threshold ≥ {DROP_WAIT_PCT:.1f}%) with {confidence_level} confidence."
        )

    # Rule 3: Current price is within 5% of historical min OR >= 10% below historical average
    elif current > 0 and (pct_above_min <= NEAR_HIST_MIN_PCT or pct_below_avg >= BELOW_HIST_AVG_PCT):
        label = "GOOD DEAL"
        reasons = []
        if pct_above_min <= NEAR_HIST_MIN_PCT:
            reasons.append(f"within {max(0.0, pct_above_min):.1f}% of its historical minimum ({format_inr(h_min)})")
            triggered_rules.append(
                f"Rule 3a matched: current {format_inr(current)} is {max(0.0, pct_above_min):.1f}% "
                f"above historical min {format_inr(h_min)} (threshold ≤ {NEAR_HIST_MIN_PCT:.1f}%)."
            )
        if pct_below_avg >= BELOW_HIST_AVG_PCT:
            reasons.append(f"{pct_below_avg:.1f}% below its historical average ({format_inr(h_avg)})")
            triggered_rules.append(
                f"Rule 3b matched: current {format_inr(current)} is {pct_below_avg:.1f}% "
                f"below historical avg {format_inr(h_avg)} (threshold ≥ {BELOW_HIST_AVG_PCT:.1f}%)."
            )
        explanation = f"Current price ({format_inr(current)}) is " + " and ".join(reasons) + "."
        expected_savings = vs_avg_savings_inr

    # Rule 4: Stable / small expected change
    else:
        label = "BUY NOW"
        explanation = (
            f"Price appears relatively stable near {format_inr(current)} with no large "
            f"drop (≥ {DROP_WAIT_PCT:.0f}%) forecasted over the next 30 days."
        )
        expected_savings = forecast_savings_inr if forecast_savings_inr > 0 else vs_avg_savings_inr
        triggered_rules.append(
            f"Rule 4 matched: no strong increase (≥ {INCREASE_ALERT_PCT:.1f}%), drop "
            f"(≥ {DROP_WAIT_PCT:.1f}%), or deep historical discount rule triggered."
        )

    # Rule 5: Soften wording whenever confidence is Low or predictions are missing
    if not horizon_preds or not _confidence_at_least(confidence_level):
        explanation = (
            f"{explanation} Forecast uncertain — consider tracking this product before deciding."
        )
        triggered_rules.append(
            f"Rule 5 notice: confidence is '{confidence_level}' (or forecast missing), "
            "so high-certainty increase/drop rules were held back and wording was softened."
        )

    # Always include context metrics for full transparency in "Why this recommendation?"
    triggered_rules.append(
        f"Context: 7-day trend {trend_7d_pct:+.1f}%, 30-day trend {trend_30d_pct:+.1f}%, "
        f"historical min {format_inr(h_min)}, historical avg {format_inr(h_avg)}."
    )

    style = RECOMMENDATION_STYLES[label]
    return {
        "label": label,
        "badge_class": style["badge_class"],
        "icon": style["icon"],
        "explanation": explanation,
        "expected_savings_inr": round(expected_savings, 2),
        "confidence_level": confidence_level if horizon_preds else "Low",
        "trend_7d_pct": round(float(trend_7d_pct), 1),
        "trend_30d_pct": round(float(trend_30d_pct), 1),
        "triggered_rules": triggered_rules,
        "disclaimer": DISCLAIMER_TEXT,
    }


def recommend_for_product_view(product_view: dict, trend_7d_pct: float = 0.0, trend_30d_pct: float = 0.0) -> dict:
    """Adapter converting a catalog_service product dict into evaluate_recommendation()."""
    forecasts = product_view.get("forecasts") or {}
    p7 = forecasts.get(7, {}).get("predicted_price_inr") if forecasts.get(7) else None
    p15 = forecasts.get(15, {}).get("predicted_price_inr") if forecasts.get(15) else None
    p30 = forecasts.get(30, {}).get("predicted_price_inr") if forecasts.get(30) else None
    conf = product_view.get("confidence_level", "Low")

    return evaluate_recommendation(
        current_price=product_view.get("current_price", 0.0),
        hist_min=product_view.get("min_price", 0.0),
        hist_avg=product_view.get("avg_price", 0.0),
        pred_7d=p7,
        pred_15d=p15,
        pred_30d=p30,
        confidence_level=conf,
        trend_7d_pct=trend_7d_pct,
        trend_30d_pct=trend_30d_pct,
    )
