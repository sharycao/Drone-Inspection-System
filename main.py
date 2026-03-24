from datetime import date
import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "inspections.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inspections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inspection_date TEXT NOT NULL,
                vessel_name TEXT NOT NULL,
                danger_level TEXT NOT NULL CHECK(danger_level IN ('高', '中', '低')),
                drone_code TEXT NOT NULL,
                result_description TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


class InspectionBase(BaseModel):
    inspection_date: date = Field(..., description="巡检日期")
    vessel_name: str = Field(..., min_length=1, description="水上交通工具名称")
    danger_level: Literal["高", "中", "低"] = Field(..., description="危险等级")
    drone_code: str = Field(..., min_length=1, description="无人机编号")
    result_description: str = Field(..., min_length=1, description="巡检结果描述")


class InspectionCreate(InspectionBase):
    pass


class InspectionUpdate(InspectionBase):
    pass


class InspectionOut(InspectionBase):
    id: int


app = FastAPI(title="无人机危险环境水上交通工具巡检记录系统")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    init_db()


@app.get("/", response_class=FileResponse)
def serve_index() -> FileResponse:
    index_file = BASE_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html 未找到")
    return FileResponse(index_file)


@app.get("/api/inspections", response_model=list[InspectionOut])
def list_inspections() -> list[InspectionOut]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, inspection_date, vessel_name, danger_level, drone_code, result_description
            FROM inspections
            ORDER BY inspection_date DESC, id DESC
            """
        ).fetchall()
        return [InspectionOut(**dict(row)) for row in rows]
    finally:
        conn.close()


@app.get("/api/inspections/{inspection_id}", response_model=InspectionOut)
def get_inspection(inspection_id: int) -> InspectionOut:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, inspection_date, vessel_name, danger_level, drone_code, result_description
            FROM inspections
            WHERE id = ?
            """,
            (inspection_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="记录不存在")
        return InspectionOut(**dict(row))
    finally:
        conn.close()


@app.post("/api/inspections", response_model=InspectionOut, status_code=201)
def create_inspection(payload: InspectionCreate) -> InspectionOut:
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO inspections (inspection_date, vessel_name, danger_level, drone_code, result_description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.inspection_date.isoformat(),
                payload.vessel_name.strip(),
                payload.danger_level,
                payload.drone_code.strip(),
                payload.result_description.strip(),
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        row = conn.execute(
            """
            SELECT id, inspection_date, vessel_name, danger_level, drone_code, result_description
            FROM inspections
            WHERE id = ?
            """,
            (new_id,),
        ).fetchone()
        return InspectionOut(**dict(row))
    finally:
        conn.close()


@app.put("/api/inspections/{inspection_id}", response_model=InspectionOut)
def update_inspection(inspection_id: int, payload: InspectionUpdate) -> InspectionOut:
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM inspections WHERE id = ?", (inspection_id,)
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="记录不存在")

        conn.execute(
            """
            UPDATE inspections
            SET inspection_date = ?, vessel_name = ?, danger_level = ?, drone_code = ?, result_description = ?
            WHERE id = ?
            """,
            (
                payload.inspection_date.isoformat(),
                payload.vessel_name.strip(),
                payload.danger_level,
                payload.drone_code.strip(),
                payload.result_description.strip(),
                inspection_id,
            ),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT id, inspection_date, vessel_name, danger_level, drone_code, result_description
            FROM inspections
            WHERE id = ?
            """,
            (inspection_id,),
        ).fetchone()
        return InspectionOut(**dict(row))
    finally:
        conn.close()


@app.delete("/api/inspections/{inspection_id}", status_code=204)
def delete_inspection(inspection_id: int) -> None:
    conn = get_connection()
    try:
        cursor = conn.execute("DELETE FROM inspections WHERE id = ?", (inspection_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="记录不存在")
    finally:
        conn.close()

