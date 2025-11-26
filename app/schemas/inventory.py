"""
Inventory Schemas

재고 관련 Pydantic 스키마를 정의합니다.

Schemas:
    InventoryCreate: 재고 생성 요청
    InventoryUpdate: 재고 수정 요청
    InventoryStockUpdate: 재고 수량 조정 요청
    InventoryResponse: 재고 응답
    InventoryListResponse: 재고 목록 응답
    InventoryStats: 재고 통계

Features:
    - 카테고리별 재고 관리 (nail_polish, equipment, vehicle 등)
    - 재고 부족 알림
    - SKU 관리
    - 가격 정보
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class InventoryCreate(BaseModel):
    """
    재고 생성 요청 스키마

    관리자가 새로운 재고 아이템을 등록합니다.
    """
    branch_id: UUID = Field(..., description="지점 ID")
    category: str = Field(..., description="카테고리 (nail_polish, equipment, vehicle 등)")
    name: str = Field(..., max_length=200, description="재고 이름")
    sku: str = Field(..., max_length=50, description="SKU (Stock Keeping Unit)")
    description: Optional[str] = Field(None, description="재고 설명")
    unit: str = Field(..., max_length=20, description="단위 (개, 병, 대 등)")
    quantity: int = Field(default=0, ge=0, description="현재 수량")
    min_quantity: int = Field(default=0, ge=0, description="최소 수량 (알림 기준)")
    max_quantity: Optional[int] = Field(None, ge=0, description="최대 수량")
    cost_price: Optional[float] = Field(None, ge=0, description="원가")
    selling_price: Optional[float] = Field(None, ge=0, description="판매가")
    images: Optional[List[str]] = Field(default_factory=list, description="이미지 URL 리스트")

    @field_validator('category')
    @classmethod
    def validate_category(cls, v):
        """카테고리 검증"""
        allowed_categories = [
            "nail_polish", "nail_art_tool", "equipment",
            "vehicle", "consumable", "other"
        ]
        if v not in allowed_categories:
            raise ValueError(f"category는 {', '.join(allowed_categories)} 중 하나여야 합니다")
        return v

    @field_validator('max_quantity')
    @classmethod
    def validate_max_quantity(cls, v, info):
        """최대 수량이 최소 수량보다 크거나 같은지 검증"""
        if v is not None and 'min_quantity' in info.data:
            if v < info.data['min_quantity']:
                raise ValueError("최대 수량은 최소 수량보다 크거나 같아야 합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "category": "nail_polish",
                "name": "젤네일 - 레드 (RD-001)",
                "sku": "NP-GEL-RD001",
                "description": "고광택 레드 젤네일 폴리쉬",
                "unit": "병",
                "quantity": 50,
                "min_quantity": 10,
                "max_quantity": 100,
                "cost_price": 8000,
                "selling_price": 15000,
                "images": ["https://s3.../nail-polish-red.jpg"]
            }
        }


class InventoryUpdate(BaseModel):
    """
    재고 수정 요청 스키마

    재고 정보를 수정합니다. 모든 필드가 선택적입니다.
    """
    name: Optional[str] = Field(None, max_length=200, description="재고 이름")
    description: Optional[str] = Field(None, description="재고 설명")
    category: Optional[str] = Field(None, description="카테고리")
    unit: Optional[str] = Field(None, max_length=20, description="단위")
    min_quantity: Optional[int] = Field(None, ge=0, description="최소 수량")
    max_quantity: Optional[int] = Field(None, ge=0, description="최대 수량")
    cost_price: Optional[float] = Field(None, ge=0, description="원가")
    selling_price: Optional[float] = Field(None, ge=0, description="판매가")
    images: Optional[List[str]] = Field(None, description="이미지 URL 리스트")
    is_active: Optional[bool] = Field(None, description="활성 상태")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "젤네일 - 레드 (RD-001) - 신상품",
                "selling_price": 18000,
                "is_active": True
            }
        }


class InventoryStockUpdate(BaseModel):
    """
    재고 수량 조정 요청 스키마

    재고 입고/출고 시 사용합니다.
    """
    adjustment_type: str = Field(
        ...,
        description="조정 타입 (add: 입고, subtract: 출고, set: 설정)"
    )
    quantity: int = Field(..., ge=0, description="수량")
    reason: Optional[str] = Field(None, description="사유")

    @field_validator('adjustment_type')
    @classmethod
    def validate_adjustment_type(cls, v):
        """조정 타입 검증"""
        allowed_types = ["add", "subtract", "set"]
        if v not in allowed_types:
            raise ValueError(f"adjustment_type은 {', '.join(allowed_types)} 중 하나여야 합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "adjustment_type": "add",
                "quantity": 20,
                "reason": "신규 입고"
            }
        }


class InventoryResponse(BaseModel):
    """
    재고 응답 스키마

    재고 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    branch_id: UUID
    branch_name: str = Field(..., description="지점 이름")
    category: str
    name: str
    sku: str
    description: Optional[str] = None
    unit: str
    quantity: int
    min_quantity: int
    max_quantity: Optional[int] = None
    cost_price: Optional[float] = None
    selling_price: Optional[float] = None
    status: str = Field(..., description="재고 상태 (available, low_stock, out_of_stock)")
    is_active: bool
    images: List[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "branch_id": "660e8400-e29b-41d4-a716-446655440000",
                "branch_name": "강남점",
                "category": "nail_polish",
                "name": "젤네일 - 레드 (RD-001)",
                "sku": "NP-GEL-RD001",
                "description": "고광택 레드 젤네일 폴리쉬",
                "unit": "병",
                "quantity": 50,
                "min_quantity": 10,
                "max_quantity": 100,
                "cost_price": 8000,
                "selling_price": 15000,
                "status": "available",
                "is_active": True,
                "images": ["https://s3.../nail-polish-red.jpg"],
                "created_at": "2025-01-20T10:00:00Z",
                "updated_at": "2025-01-20T10:00:00Z"
            }
        }


class InventoryListResponse(BaseModel):
    """
    재고 목록 응답 스키마

    페이지네이션된 재고 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 재고 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[InventoryResponse] = Field(..., description="재고 목록")
    low_stock_count: int = Field(..., description="재고 부족 아이템 개수")
    out_of_stock_count: int = Field(..., description="재고 없음 아이템 개수")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 150,
                "page": 1,
                "size": 20,
                "items": [],
                "low_stock_count": 12,
                "out_of_stock_count": 3
            }
        }


class InventoryStats(BaseModel):
    """
    재고 통계 응답 스키마

    재고 현황을 요약하여 반환합니다.
    """
    total_items: int = Field(..., description="전체 재고 아이템 개수")
    total_value: float = Field(..., description="총 재고 가치 (원가 기준)")
    by_category: Dict[str, int] = Field(
        ...,
        description="카테고리별 아이템 개수",
        examples=[{"nail_polish": 80, "equipment": 30, "vehicle": 5}]
    )
    by_status: Dict[str, int] = Field(
        ...,
        description="상태별 아이템 개수",
        examples=[{"available": 120, "low_stock": 20, "out_of_stock": 10}]
    )
    low_stock_items: List[InventoryResponse] = Field(
        ...,
        description="재고 부족 아이템 목록 (최대 10개)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "total_items": 150,
                "total_value": 12500000,
                "by_category": {
                    "nail_polish": 80,
                    "nail_art_tool": 40,
                    "equipment": 25,
                    "vehicle": 5
                },
                "by_status": {
                    "available": 120,
                    "low_stock": 20,
                    "out_of_stock": 10
                },
                "low_stock_items": []
            }
        }
