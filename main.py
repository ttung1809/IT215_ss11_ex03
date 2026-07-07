from datetime import datetime
from enum import Enum

from fastapi import FastAPI, HTTPException, Request, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Enum as SQLEnum
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import IntegrityError

# ==========================
# MySQL Config
# ==========================
DATABASE_URL = "mysql+pymysql://root:123456@localhost/medical_db"
# Đổi lại user/password/database cho phù hợp

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

Base = declarative_base()

# ==========================
# Database Model
# ==========================
class DeviceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class MedicalDevice(Base):
    __tablename__ = "medical_devices"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_code = Column(String(50), unique=True, nullable=False)
    device_name = Column(String(255), nullable=False)
    department = Column(String(100), nullable=False)
    status = Column(SQLEnum(DeviceStatus), default=DeviceStatus.ACTIVE, nullable=False)


Base.metadata.create_all(bind=engine)

# ==========================
# FastAPI
# ==========================
app = FastAPI()

# ==========================
# Dependency
# ==========================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================
# Pydantic
# ==========================
class MedicalDeviceCreate(BaseModel):
    device_code: str
    device_name: str
    department: str
    status: DeviceStatus = DeviceStatus.ACTIVE


# ==========================
# Response Format
# ==========================
def response_format(request: Request, status_code: int, message: str, data=None, error=None):
    return {
        "statusCode": status_code,
        "message": message,
        "error": error,
        "data": data,
        "path": request.url.path,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


# ==========================
# Exception Handler
# ==========================
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content=response_format(
            request,
            exc.status_code,
            exc.detail,
            None,
            "Not Found" if exc.status_code == 404 else "Bad Request",
        ),
    )


# ==========================
# POST
# ==========================
@app.post("/devices", status_code=status.HTTP_201_CREATED)
def create_device(
    device: MedicalDeviceCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    new_device = MedicalDevice(**device.model_dump())

    try:
        db.add(new_device)
        db.commit()
        db.refresh(new_device)

        return response_format(
            request,
            201,
            "Thêm thiết bị y tế thành công",
            {
                "id": new_device.id,
                "device_code": new_device.device_code,
                "device_name": new_device.device_name,
                "department": new_device.department,
                "status": new_device.status.value,
            },
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Device code already exists",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Database error",
        )


# ==========================
# GET ALL
# ==========================
@app.get("/devices")
def get_all_devices(
    request: Request,
    db: Session = Depends(get_db),
):
    devices = db.query(MedicalDevice).all()

    data = []

    for d in devices:
        data.append(
            {
                "id": d.id,
                "device_code": d.device_code,
                "device_name": d.device_name,
                "department": d.department,
                "status": d.status.value,
            }
        )

    return response_format(
        request,
        200,
        "Lấy danh sách thành công",
        data,
    )


# ==========================
# GET BY ID
# ==========================
@app.get("/devices/{device_id}")
def get_device(
    device_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    device = db.query(MedicalDevice).filter(MedicalDevice.id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=404,
            detail="Device not found",
        )

    return response_format(
        request,
        200,
        "Lấy chi tiết thành công",
        {
            "id": device.id,
            "device_code": device.device_code,
            "device_name": device.device_name,
            "department": device.department,
            "status": device.status.value,
        },
    )


# ==========================
# Run
# uvicorn main:app --reload
# ==========================