"""Seed three fictional historical RCAs for the investigations register and recurrence banner."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import Investigation


def seed() -> int:
    Base.metadata.create_all(bind=engine)
    now = datetime.now(timezone.utc)
    records = [
        {
            "rca_no": f"RCA-{now.year}-0011",
            "deviation_ref": "DEV-HIST-301",
            "product": "Zorvantine HCl",
            "batch_no": "ZV-H-301",
            "equipment_id": "R-301",
            "deviation_type": "temperature_excursion",
            "occurred_at": now - timedelta(days=210),
            "analysis": {
                "problem_statement": "Crystallizer temperature exceeded its aging-hold range.",
                "causes": [{"id": "seed-cause-301", "statement": "The temperature-hold procedure lacked an independent verification step.", "status": "confirmed"}],
                "capa": [{"id": "seed-capa-301", "type": "corrective", "description": "Retrain operators on the existing alarm-response procedure.", "rationale": "This was the only action recorded in the prior plan."}],
            },
        },
        {
            "rca_no": f"RCA-{now.year}-0008",
            "deviation_ref": "DEV-HIST-OOS",
            "product": "Zorvantine HCl",
            "batch_no": "ZV-H-118",
            "equipment_id": "HPLC-14",
            "deviation_type": "oos_result",
            "occurred_at": now - timedelta(days=145),
            "analysis": {
                "problem_statement": "An unspecified impurity exceeded its release limit.",
                "causes": [{"id": "seed-cause-oos", "statement": "The new column lot may have contributed to the observed response.", "status": "confirmed"}],
                "capa": [{"id": "seed-capa-oos", "type": "preventive", "description": "Add a column-lot suitability review to the method transfer checklist."}],
            },
        },
        {
            "rca_no": f"RCA-{now.year}-0004",
            "deviation_ref": "DEV-HIST-DRYER",
            "product": "Zorvantine HCl",
            "batch_no": "ZV-H-064",
            "equipment_id": "DR-22",
            "deviation_type": "drying_residual_solvent",
            "occurred_at": now - timedelta(days=80),
            "analysis": {
                "problem_statement": "Residual methanol exceeded the release limit after drying.",
                "causes": [{"id": "seed-cause-dryer", "statement": "The dryer loading check did not prevent operation above the validated load.", "status": "confirmed"}],
                "capa": [{"id": "seed-capa-dryer", "type": "corrective", "description": "Add a second-person verification of the dryer load record."}],
            },
        },
    ]

    created = 0
    session = SessionLocal()
    try:
        for item in records:
            if session.scalar(select(Investigation.id).where(Investigation.rca_no == item["rca_no"])):
                continue
            record = Investigation(
                **item,
                status="submitted",
                created_by="Seed data",
                created_at=item["occurred_at"],
                updated_at=item["occurred_at"],
                scalar_provenance={},
            )
            session.add(record)
            created += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    return created


if __name__ == "__main__":
    count = seed()
    print(f"Seeded {count} synthetic historical RCA investigations.")
