"""RQ worker for report export jobs — writes CSV + PDF + JSON to MinIO."""
import asyncio
import csv
import io
import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog

from app.db.session import get_session

log = structlog.get_logger()


def generate_report_job(export_id_str: str, tenant_id_str: str) -> None:
    asyncio.run(_run(uuid.UUID(export_id_str), uuid.UUID(tenant_id_str)))


async def _run(export_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("reporting_worker_start", export_id=export_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from sqlalchemy import select

            from app.models.mode_change import ModeChange
            from app.models.recommendation import Recommendation
            from app.models.report import ReportExport
            from app.models.tenant import Tenant
            from app.models.validation import ValidationRecord
            from app.models.workload import Workload

            result = await db.execute(
                select(ReportExport).where(ReportExport.id == export_id)
            )
            export = result.scalar_one_or_none()
            if export is None:
                log.warning("reporting_worker_export_not_found", export_id=export_id)
                return

            export.status = "running"
            await db.flush()

            tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
            tenant = tenant_result.scalar_one()

            from_dt = export.period_from or tenant.created_at
            to_dt = export.period_to or datetime.now(UTC)

            # Fetch rank-1 Recommendations in period
            recs_result = await db.execute(
                select(Recommendation, Workload.workload_class)
                .join(Workload, Workload.id == Recommendation.workload_id)
                .where(
                    Recommendation.tenant_id == tenant_id,
                    Recommendation.rank == 1,
                    Recommendation.generated_at >= from_dt,
                    Recommendation.generated_at <= to_dt,
                )
                .order_by(Recommendation.generated_at.desc())
            )
            recs = recs_result.all()

            # Fetch ValidationRecords in period
            vr_result = await db.execute(
                select(ValidationRecord).where(
                    ValidationRecord.tenant_id == tenant_id,
                    ValidationRecord.recorded_at >= from_dt,
                    ValidationRecord.recorded_at <= to_dt,
                )
            )
            val_records = vr_result.scalars().all()

            # Fetch ModeChange audit trail
            mc_result = await db.execute(
                select(ModeChange)
                .where(ModeChange.tenant_id == tenant_id)
                .order_by(ModeChange.created_at)
            )
            mode_changes = mc_result.scalars().all()

            from app.core.storage import generate_presigned_url, upload_bytes

            if export.format == "json":
                json_bytes = _build_json(from_dt, to_dt, recs, val_records, mode_changes)
                s3_key = f"{tenant_id}/{export_id}/report.json"
                upload_bytes(s3_key, json_bytes, "application/json")
            else:
                csv_bytes = _build_csv(recs, val_records)
                pdf_bytes = _build_pdf(tenant, from_dt, to_dt, recs, val_records, mode_changes)
                csv_key = f"{tenant_id}/{export_id}/report.csv"
                pdf_key = f"{tenant_id}/{export_id}/report.pdf"
                upload_bytes(csv_key, csv_bytes, "text/csv")
                upload_bytes(pdf_key, pdf_bytes, "application/pdf")
                s3_key = pdf_key if export.format == "pdf" else csv_key

            url = generate_presigned_url(s3_key)

            export.status = "complete"
            export.s3_key = s3_key
            export.download_url = url

    except Exception:
        log.exception("reporting_worker_error", export_id=export_id, tenant_id=tenant_id)
        async with get_session(tenant_id=tenant_id) as db:
            from sqlalchemy import select

            from app.models.report import ReportExport

            result = await db.execute(
                select(ReportExport).where(ReportExport.id == export_id)
            )
            export = result.scalar_one_or_none()
            if export is not None:
                export.status = "failed"
                export.error = "Export generation failed; see worker logs"


def _build_csv(recs: Sequence[Any], val_records: Sequence[Any]) -> bytes:
    val_by_rec_id: dict[uuid.UUID, Any] = {vr.recommendation_id: vr for vr in val_records}

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "workload_id",
        "workload_class",
        "predicted_cost_usd",
        "baseline_cost_usd",
        "cost_savings_usd",
        "predicted_co2e_kg",
        "baseline_co2e_kg",
        "carbon_savings_kg",
        "confidence",
        "generated_at",
        "variance_co2e_pct",
        "variance_cost_pct",
        "variance_latency_pct",
    ])
    for rec, wclass in recs:
        baseline = rec.naive_default_baseline
        baseline_cost = float(baseline.get("baseline_cost_usd", 0))
        baseline_co2e = float(baseline.get("baseline_co2e_kg", 0))
        vr = val_by_rec_id.get(rec.id)
        writer.writerow([
            str(rec.workload_id),
            wclass,
            f"{rec.predicted_cost_usd:.4f}",
            f"{baseline_cost:.4f}",
            f"{baseline_cost - rec.predicted_cost_usd:.4f}",
            f"{rec.predicted_co2e_kg:.4f}",
            f"{baseline_co2e:.4f}",
            f"{baseline_co2e - rec.predicted_co2e_kg:.4f}",
            f"{rec.confidence:.3f}",
            rec.generated_at.isoformat(),
            f"{vr.variance_co2e * 100:.2f}" if vr else "",
            f"{vr.variance_cost * 100:.2f}" if vr else "",
            f"{vr.variance_latency * 100:.2f}" if vr else "",
        ])
    return buf.getvalue().encode("utf-8")


def _build_pdf(
    tenant: Any,
    from_dt: datetime,
    to_dt: datetime,
    recs: Sequence[Any],
    val_records: Sequence[Any],
    mode_changes: Sequence[Any],
) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        title="AI Carbon Optimization Platform",
        subject="Prediction Accuracy | variance target < 15%",
    )
    styles = getSampleStyleSheet()
    story = []

    tenant_name = getattr(tenant, "name", "Unknown Tenant")
    generated_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    story.append(Paragraph("AI Carbon Optimization Platform", styles["Title"]))
    story.append(Paragraph(f"Tenant: {tenant_name}", styles["Heading2"]))
    story.append(Paragraph(
        f"Period: {from_dt.strftime('%Y-%m-%d')} – {to_dt.strftime('%Y-%m-%d')}",
        styles["Normal"],
    ))
    story.append(Paragraph(f"Generated: {generated_at}", styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))

    total_cost_savings = sum(
        float(rec.naive_default_baseline.get("baseline_cost_usd", 0)) - rec.predicted_cost_usd
        for rec, _ in recs
    )
    total_carbon_savings = sum(
        float(rec.naive_default_baseline.get("baseline_co2e_kg", 0)) - rec.predicted_co2e_kg
        for rec, _ in recs
    )

    summary_data = [
        ["Metric", "Value"],
        ["Total Recommendations", str(len(recs))],
        ["Total Validation Records", str(len(val_records))],
        ["Mode Changes", str(len(mode_changes))],
        ["Predicted Cost Savings (USD)", f"${total_cost_savings:.2f}"],
        ["Predicted Carbon Savings (kg CO₂e)", f"{total_carbon_savings:.2f}"],
    ]
    summary_table = Table(summary_data, colWidths=[10 * cm, 7 * cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))
    story.append(Paragraph("Summary", styles["Heading2"]))
    story.append(summary_table)
    story.append(Spacer(1, 0.5 * cm))

    top10 = recs[:10]
    wl_data = [["Workload ID", "Class", "Cost Savings ($)", "Carbon Savings (kg CO₂e)"]]
    for rec, wclass in top10:
        baseline = rec.naive_default_baseline
        cost_s = float(baseline.get("baseline_cost_usd", 0)) - rec.predicted_cost_usd
        carb_s = float(baseline.get("baseline_co2e_kg", 0)) - rec.predicted_co2e_kg
        wl_data.append([
            str(rec.workload_id)[:8] + "…",
            wclass,
            f"{cost_s:.4f}",
            f"{carb_s:.4f}",
        ])
    wl_table = Table(wl_data, colWidths=[4 * cm, 5 * cm, 4 * cm, 4 * cm])
    wl_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.append(Paragraph("Top Workloads by Recommendation", styles["Heading2"]))
    story.append(wl_table)
    story.append(Spacer(1, 0.5 * cm))

    # --- Prediction Accuracy section (principle #4) ---
    story.append(Paragraph("Prediction Accuracy", styles["Heading2"]))
    story.append(Paragraph(
        "Variance goal: &lt; 15% within 90 days of onboarding.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 0.2 * cm))

    def _mean_variance_pct(records: Sequence[Any], attr: str, window_days: int) -> str:
        cutoff = to_dt - timedelta(days=window_days)
        subset = [r for r in records if r.recorded_at >= cutoff]
        if not subset:
            return "N/A"
        return f"{sum(abs(getattr(r, attr)) for r in subset) / len(subset) * 100:.2f}%"

    variance_rolling = [
        ["Metric", "7-day mean", "30-day mean", "90-day mean"],
        [
            "CO₂e variance",
            _mean_variance_pct(val_records, "variance_co2e", 7),
            _mean_variance_pct(val_records, "variance_co2e", 30),
            _mean_variance_pct(val_records, "variance_co2e", 90),
        ],
        [
            "Cost variance",
            _mean_variance_pct(val_records, "variance_cost", 7),
            _mean_variance_pct(val_records, "variance_cost", 30),
            _mean_variance_pct(val_records, "variance_cost", 90),
        ],
        [
            "Latency variance",
            _mean_variance_pct(val_records, "variance_latency", 7),
            _mean_variance_pct(val_records, "variance_latency", 30),
            _mean_variance_pct(val_records, "variance_latency", 90),
        ],
    ]
    vr_table = Table(variance_rolling, colWidths=[5 * cm, 4 * cm, 4 * cm, 4 * cm])
    vr_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(vr_table)
    story.append(Spacer(1, 0.3 * cm))

    # Per-class variance breakdown
    rec_id_to_class: dict[uuid.UUID, str] = {rec.id: wclass for rec, wclass in recs}
    class_variance: dict[str, list[Any]] = {}
    for vr in val_records:
        wclass = rec_id_to_class.get(vr.recommendation_id)
        if wclass:
            class_variance.setdefault(wclass, []).append(vr)

    if class_variance:
        by_class_data = [["Workload Class", "Mean CO₂e Variance", "Mean Cost Variance"]]
        for wclass, records in sorted(class_variance.items()):
            mean_co2e = sum(abs(r.variance_co2e) for r in records) / len(records) * 100
            mean_cost = sum(abs(r.variance_cost) for r in records) / len(records) * 100
            by_class_data.append([wclass, f"{mean_co2e:.2f}%", f"{mean_cost:.2f}%"])
        bc_table = Table(by_class_data, colWidths=[7 * cm, 5 * cm, 5 * cm])
        bc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story.append(Paragraph("Variance by Workload Class", styles["Heading3"]))
        story.append(bc_table)
        story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph("Methodology", styles["Heading2"]))
    story.append(Paragraph(
        "<b>Naive-default baseline:</b> The (hardware, region, time, precision) configuration "
        "the customer's existing scheduler or cloud default would have selected without "
        "intervention — computed at workload submission time and frozen there.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(
        "<b>Variance:</b> (actual − predicted) / predicted per metric (cost, CO₂e, latency); "
        "goal &lt; 15% within 90 days of onboarding; auto-demotion trigger at &gt; 25% "
        "sustained variance.",
        styles["Normal"],
    ))

    doc.build(story)
    return buf.getvalue()


def _build_json(
    from_dt: datetime,
    to_dt: datetime,
    recs: Sequence[Any],
    val_records: Sequence[Any],
    mode_changes: Sequence[Any],
) -> bytes:
    data = {
        "period": {"from": from_dt.isoformat(), "to": to_dt.isoformat()},
        "summary": {
            "recommendation_count": len(recs),
            "validation_record_count": len(val_records),
            "mode_change_count": len(mode_changes),
            "total_cost_savings_usd": sum(
                float(rec.naive_default_baseline.get("baseline_cost_usd", 0))
                - rec.predicted_cost_usd
                for rec, _ in recs
            ),
            "total_carbon_savings_kg": sum(
                float(rec.naive_default_baseline.get("baseline_co2e_kg", 0)) - rec.predicted_co2e_kg
                for rec, _ in recs
            ),
        },
        "recommendations": [
            {
                "workload_id": str(rec.workload_id),
                "workload_class": wclass,
                "predicted_cost_usd": rec.predicted_cost_usd,
                "predicted_co2e_kg": rec.predicted_co2e_kg,
                "confidence": rec.confidence,
                "generated_at": rec.generated_at.isoformat(),
            }
            for rec, wclass in recs
        ],
        "validation_records": [
            {
                "recommendation_id": str(vr.recommendation_id),
                "variance_co2e": vr.variance_co2e,
                "variance_cost": vr.variance_cost,
                "variance_latency": vr.variance_latency,
                "recorded_at": vr.recorded_at.isoformat(),
            }
            for vr in val_records
        ],
        "mode_changes": [
            {
                "from_mode": mc.from_mode,
                "to_mode": mc.to_mode,
                "triggered_by": mc.triggered_by,
                "reason": mc.reason,
                "created_at": mc.created_at.isoformat(),
            }
            for mc in mode_changes
        ],
    }
    return json.dumps(data, default=str).encode("utf-8")
