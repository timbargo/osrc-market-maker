from __future__ import annotations

from dataclasses import dataclass

from osrs_ge.models import FlipOpportunity


@dataclass
class Alert:
    item_name: str
    item_id: int
    alert_type: str
    message: str
    severity: str = "info"  # info, warning, critical


def detect_alerts(
    current: list[FlipOpportunity],
    previous: list[FlipOpportunity] | None,
) -> list[Alert]:
    if previous is None:
        return []

    prev_by_id = {f.item_id: f for f in previous}
    alerts: list[Alert] = []

    for flip in current:
        prev = prev_by_id.get(flip.item_id)
        if prev is None:
            if flip.roi > 0.10:
                alerts.append(Alert(
                    item_name=flip.name,
                    item_id=flip.item_id,
                    alert_type="new_high_roi",
                    message=f"New opportunity: {flip.roi:.1%} ROI, {flip.profit:,}gp profit",
                    severity="warning",
                ))
            continue

        # Margin spike: profit increased >100%
        if prev.profit > 0 and flip.profit / prev.profit > 2.0:
            alerts.append(Alert(
                item_name=flip.name,
                item_id=flip.item_id,
                alert_type="margin_spike",
                message=f"Margin spiked: {prev.profit:,} -> {flip.profit:,}gp",
                severity="critical",
            ))

        # Margin collapse
        if prev.profit > 100 and flip.profit < prev.profit * 0.3:
            alerts.append(Alert(
                item_name=flip.name,
                item_id=flip.item_id,
                alert_type="margin_collapse",
                message=f"Margin collapsed: {prev.profit:,} -> {flip.profit:,}gp",
                severity="warning",
            ))

        # Price drop >10%
        if prev.buy_price > 0 and flip.buy_price < prev.buy_price * 0.9:
            alerts.append(Alert(
                item_name=flip.name,
                item_id=flip.item_id,
                alert_type="price_drop",
                message=f"Price dropped: {prev.buy_price:,} -> {flip.buy_price:,}gp",
                severity="warning",
            ))

    return alerts
