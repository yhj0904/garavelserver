"""
Test Data Seeding Script

테스트를 위한 샘플 데이터를 데이터베이스에 생성합니다.

생성 데이터:
- 마스터 관리자 계정 1개
- 지점 3개 (강남점, 홍대점, 신촌점)
- 지점별 직원 2~3명
- 샘플 예약 5개
"""
import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.branch import Branch
from app.models.staff import Staff
from app.models.booking import Booking, BookingStatus, PaymentStatus


async def create_users(db: AsyncSession):
    """사용자 계정 생성"""
    print("Creating users...")

    users = [
        User(
            email="admin@garavel.com",
            name="마스터 관리자",
            password_hash=get_password_hash("admin1234"),
            role=UserRole.MASTER_ADMIN,
            phone="010-0000-0000",
            is_verified=True,
            is_active=True,
        ),
        User(
            email="user1@test.com",
            name="김고객",
            password_hash=get_password_hash("test1234"),
            role=UserRole.USER,
            phone="010-1111-1111",
            is_verified=True,
            is_active=True,
        ),
        User(
            email="user2@test.com",
            name="이고객",
            password_hash=get_password_hash("test1234"),
            role=UserRole.USER,
            phone="010-2222-2222",
            is_verified=True,
            is_active=True,
        ),
        User(
            email="user3@test.com",
            name="박고객",
            password_hash=get_password_hash("test1234"),
            role=UserRole.USER,
            phone="010-3333-3333",
            is_verified=True,
            is_active=True,
        ),
    ]

    db.add_all(users)
    await db.flush()
    print(f"✅ Created {len(users)} users")
    return users


async def create_branches(db: AsyncSession, admin_user: User):
    """지점 생성"""
    print("Creating branches...")

    branches = [
        Branch(
            name="가라벨 강남점",
            code="BR-GANGNAM",
            description="강남역 인근 프리미엄 네일샵",
            address="서울특별시 강남구 테헤란로 123",
            address_detail="2층",
            postal_code="06234",
            latitude=37.498095,
            longitude=127.027610,
            phone="02-1234-5678",
            email="gangnam@garavel.com",
            kakao_channel="garavel_gangnam",
            business_hours={
                "weekdays": {"open": "10:00", "close": "21:00"},
                "saturday": {"open": "10:00", "close": "20:00"},
                "sunday": {"open": "11:00", "close": "19:00"}
            },
            facilities=["parking", "wifi", "wheelchair_access", "waiting_lounge"],
            capacity={"nail_stations": 8, "pedicure_stations": 4},
            is_active=True,
            manager_id=admin_user.id,
        ),
        Branch(
            name="가라벨 홍대점",
            code="BR-HONGDAE",
            description="젊은 감각의 홍대 네일샵",
            address="서울특별시 마포구 양화로 456",
            address_detail="3층",
            postal_code="04044",
            latitude=37.556785,
            longitude=126.924380,
            phone="02-2345-6789",
            email="hongdae@garavel.com",
            kakao_channel="garavel_hongdae",
            business_hours={
                "weekdays": {"open": "11:00", "close": "22:00"},
                "saturday": {"open": "11:00", "close": "22:00"},
                "sunday": {"open": "12:00", "close": "21:00"}
            },
            facilities=["wifi", "waiting_lounge", "photo_zone"],
            capacity={"nail_stations": 6, "pedicure_stations": 3},
            is_active=True,
            manager_id=admin_user.id,
        ),
        Branch(
            name="가라벨 신촌점",
            code="BR-SINCHON",
            description="신촌역 바로 앞 편리한 네일샵",
            address="서울특별시 서대문구 신촌로 789",
            address_detail="1층",
            postal_code="03789",
            latitude=37.555946,
            longitude=126.936893,
            phone="02-3456-7890",
            email="sinchon@garavel.com",
            kakao_channel="garavel_sinchon",
            business_hours={
                "weekdays": {"open": "10:00", "close": "21:00"},
                "saturday": {"open": "10:00", "close": "21:00"},
                "sunday": {"open": "11:00", "close": "20:00"}
            },
            facilities=["wifi", "wheelchair_access"],
            capacity={"nail_stations": 5, "pedicure_stations": 2},
            is_active=True,
            manager_id=admin_user.id,
        ),
    ]

    db.add_all(branches)
    await db.flush()
    print(f"✅ Created {len(branches)} branches")
    return branches


async def create_staff(db: AsyncSession, branches: list[Branch]):
    """직원 생성"""
    print("Creating staff...")

    staff_list = [
        # 강남점 직원
        Staff(
            employee_number="EMP-001",
            name="김네일",
            nickname="네일쌤",
            phone="010-1000-0001",
            email="kim.nail@garavel.com",
            branch_id=branches[0].id,
            position="수석 네일리스트",
            specialties=["젤네일", "네일아트", "속눈썹연장"],
            skills=[
                {"skill": "젤네일", "level": "expert"},
                {"skill": "네일아트", "level": "expert"},
                {"skill": "속눈썹연장", "level": "intermediate"}
            ],
            certifications=["네일아트 1급", "젤네일 전문가"],
            experience_years=5,
            hire_date="2019-01-15",
            introduction="안녕하세요! 5년차 네일리스트 김네일입니다. 세심한 관리로 고객님의 손과 발을 아름답게 가꿔드리겠습니다.",
            working_schedule={
                "monday": {"start": "10:00", "end": "19:00"},
                "tuesday": {"start": "10:00", "end": "19:00"},
                "wednesday": {"start": "10:00", "end": "19:00"},
                "thursday": {"start": "10:00", "end": "19:00"},
                "friday": {"start": "10:00", "end": "19:00"},
                "saturday": {"start": "10:00", "end": "18:00"}
            },
            rating=4.8,
            review_count=156,
            is_active=True,
            is_bookable=True,
        ),
        Staff(
            employee_number="EMP-002",
            name="이아트",
            nickname="아트쌤",
            phone="010-1000-0002",
            email="lee.art@garavel.com",
            branch_id=branches[0].id,
            position="네일리스트",
            specialties=["네일아트", "페디큐어"],
            skills=[
                {"skill": "네일아트", "level": "expert"},
                {"skill": "페디큐어", "level": "intermediate"}
            ],
            certifications=["네일아트 2급"],
            experience_years=3,
            hire_date="2021-06-01",
            introduction="트렌디한 네일 디자인을 좋아하는 이아트입니다!",
            working_schedule={
                "monday": {"start": "11:00", "end": "20:00"},
                "tuesday": {"start": "11:00", "end": "20:00"},
                "thursday": {"start": "11:00", "end": "20:00"},
                "friday": {"start": "11:00", "end": "20:00"},
                "saturday": {"start": "10:00", "end": "19:00"},
                "sunday": {"start": "11:00", "end": "18:00"}
            },
            rating=4.6,
            review_count=89,
            is_active=True,
            is_bookable=True,
        ),
        # 홍대점 직원
        Staff(
            employee_number="EMP-003",
            name="박젤리",
            nickname="젤쌤",
            phone="010-1000-0003",
            email="park.gel@garavel.com",
            branch_id=branches[1].id,
            position="수석 네일리스트",
            specialties=["젤네일", "페디큐어", "네일케어"],
            skills=[
                {"skill": "젤네일", "level": "expert"},
                {"skill": "페디큐어", "level": "expert"}
            ],
            certifications=["젤네일 전문가", "페디큐어 1급"],
            experience_years=4,
            hire_date="2020-03-20",
            introduction="홍대점에서 젤네일과 페디큐어를 담당하는 박젤리입니다.",
            working_schedule={
                "tuesday": {"start": "11:00", "end": "21:00"},
                "wednesday": {"start": "11:00", "end": "21:00"},
                "thursday": {"start": "11:00", "end": "21:00"},
                "friday": {"start": "11:00", "end": "21:00"},
                "saturday": {"start": "11:00", "end": "21:00"},
                "sunday": {"start": "12:00", "end": "20:00"}
            },
            rating=4.9,
            review_count=203,
            is_active=True,
            is_bookable=True,
        ),
        Staff(
            employee_number="EMP-004",
            name="최케어",
            nickname="케어쌤",
            phone="010-1000-0004",
            email="choi.care@garavel.com",
            branch_id=branches[1].id,
            position="네일리스트",
            specialties=["네일케어", "젤네일"],
            skills=[
                {"skill": "네일케어", "level": "expert"},
                {"skill": "젤네일", "level": "intermediate"}
            ],
            certifications=["네일케어 전문가"],
            experience_years=2,
            hire_date="2022-09-01",
            introduction="손톱 건강을 최우선으로 생각하는 최케어입니다.",
            working_schedule={
                "monday": {"start": "12:00", "end": "21:00"},
                "wednesday": {"start": "12:00", "end": "21:00"},
                "friday": {"start": "12:00", "end": "21:00"},
                "saturday": {"start": "11:00", "end": "20:00"},
                "sunday": {"start": "12:00", "end": "19:00"}
            },
            rating=4.5,
            review_count=45,
            is_active=True,
            is_bookable=True,
        ),
        # 신촌점 직원
        Staff(
            employee_number="EMP-005",
            name="정프로",
            nickname="프로쌤",
            phone="010-1000-0005",
            email="jung.pro@garavel.com",
            branch_id=branches[2].id,
            position="수석 네일리스트",
            specialties=["젤네일", "네일아트", "페디큐어", "네일케어"],
            skills=[
                {"skill": "젤네일", "level": "expert"},
                {"skill": "네일아트", "level": "expert"},
                {"skill": "페디큐어", "level": "expert"},
                {"skill": "네일케어", "level": "expert"}
            ],
            certifications=["네일아트 1급", "젤네일 전문가", "페디큐어 1급"],
            experience_years=7,
            hire_date="2017-05-10",
            introduction="7년 경력의 올라운더 네일리스트 정프로입니다. 모든 서비스 가능합니다!",
            working_schedule={
                "monday": {"start": "10:00", "end": "19:00"},
                "tuesday": {"start": "10:00", "end": "19:00"},
                "wednesday": {"start": "10:00", "end": "19:00"},
                "thursday": {"start": "10:00", "end": "19:00"},
                "friday": {"start": "10:00", "end": "19:00"},
                "saturday": {"start": "10:00", "end": "20:00"}
            },
            rating=4.95,
            review_count=312,
            is_active=True,
            is_bookable=True,
        ),
    ]

    db.add_all(staff_list)
    await db.flush()
    print(f"✅ Created {len(staff_list)} staff")
    return staff_list


async def create_bookings(db: AsyncSession, users: list[User], branches: list[Branch], staff_list: list[Staff]):
    """예약 생성"""
    print("Creating bookings...")

    base_date = datetime.now()

    bookings = [
        # 과거 완료된 예약
        Booking(
            booking_number="B202501200001",
            user_id=users[1].id,
            branch_id=branches[0].id,
            staff_id=staff_list[0].id,
            service_type="gel_nail",
            service_name="젤네일 기본",
            scheduled_date=(base_date - timedelta(days=5)).strftime("%Y-%m-%d"),
            scheduled_time="14:00",
            duration_minutes=90,
            scheduled_at=base_date - timedelta(days=5, hours=-14),
            end_at=base_date - timedelta(days=5, hours=-12, minutes=-30),
            status=BookingStatus.COMPLETED,
            payment_status=PaymentStatus.COMPLETED,
            original_price=50000,
            final_price=50000,
            payment_method="card",
            paid_amount=50000,
            paid_at=base_date - timedelta(days=5, hours=-2),
            customer_requests="밝은 핑크색으로 부탁드립니다",
            started_at=base_date - timedelta(days=5, hours=-14),
            completed_at=base_date - timedelta(days=5, hours=-12, minutes=-30),
        ),
        # 오늘 확정된 예약
        Booking(
            booking_number="B202501250001",
            user_id=users[2].id,
            branch_id=branches[1].id,
            staff_id=staff_list[2].id,
            service_type="nail_art",
            service_name="네일아트 프리미엄",
            scheduled_date=base_date.strftime("%Y-%m-%d"),
            scheduled_time="15:00",
            duration_minutes=120,
            scheduled_at=base_date.replace(hour=15, minute=0),
            end_at=base_date.replace(hour=17, minute=0),
            status=BookingStatus.CONFIRMED,
            payment_status=PaymentStatus.COMPLETED,
            original_price=80000,
            final_price=80000,
            payment_method="card",
            paid_amount=80000,
            paid_at=base_date - timedelta(hours=2),
            customer_requests="체크 패턴 디자인 원해요",
        ),
        # 내일 예약
        Booking(
            booking_number="B202501260001",
            user_id=users[1].id,
            branch_id=branches[0].id,
            staff_id=staff_list[1].id,
            service_type="pedicure",
            service_name="페디큐어 기본",
            scheduled_date=(base_date + timedelta(days=1)).strftime("%Y-%m-%d"),
            scheduled_time="11:00",
            duration_minutes=60,
            scheduled_at=base_date + timedelta(days=1, hours=-13),
            end_at=base_date + timedelta(days=1, hours=-12),
            status=BookingStatus.CONFIRMED,
            payment_status=PaymentStatus.COMPLETED,
            original_price=45000,
            final_price=45000,
            payment_method="card",
            paid_amount=45000,
            paid_at=base_date - timedelta(minutes=30),
        ),
        # 다음주 예약
        Booking(
            booking_number="B202502010001",
            user_id=users[3].id,
            branch_id=branches[2].id,
            staff_id=staff_list[4].id,
            service_type="gel_nail",
            service_name="젤네일 + 네일케어",
            scheduled_date=(base_date + timedelta(days=7)).strftime("%Y-%m-%d"),
            scheduled_time="13:00",
            duration_minutes=100,
            scheduled_at=base_date + timedelta(days=7, hours=-11),
            end_at=base_date + timedelta(days=7, hours=-9, minutes=-20),
            status=BookingStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            original_price=60000,
            final_price=60000,
        ),
        # 결제 대기 예약
        Booking(
            booking_number="B202501250002",
            user_id=users[2].id,
            branch_id=branches[1].id,
            staff_id=staff_list[3].id,
            service_type="nail_care",
            service_name="손톱 건강 케어",
            scheduled_date=(base_date + timedelta(days=3)).strftime("%Y-%m-%d"),
            scheduled_time="16:00",
            duration_minutes=45,
            scheduled_at=base_date + timedelta(days=3, hours=-8),
            end_at=base_date + timedelta(days=3, hours=-7, minutes=-15),
            status=BookingStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            original_price=35000,
            final_price=35000,
            customer_requests="손톱이 많이 약해져서 케어 필요합니다",
        ),
    ]

    db.add_all(bookings)
    await db.flush()
    print(f"✅ Created {len(bookings)} bookings")
    return bookings


async def seed_all():
    """모든 테스트 데이터 생성"""
    print("\n🌱 Starting database seeding...\n")

    async with AsyncSessionLocal() as db:
        try:
            # 1. 사용자 생성
            users = await create_users(db)

            # 2. 지점 생성
            branches = await create_branches(db, users[0])

            # 3. 직원 생성
            staff_list = await create_staff(db, branches)

            # 4. 예약 생성
            bookings = await create_bookings(db, users, branches, staff_list)

            # 커밋
            await db.commit()

            print("\n✅ Database seeding completed successfully!\n")
            print("📊 Summary:")
            print(f"  - Users: {len(users)}")
            print(f"  - Branches: {len(branches)}")
            print(f"  - Staff: {len(staff_list)}")
            print(f"  - Bookings: {len(bookings)}")
            print("\n📝 Test Accounts:")
            print("  - Admin: admin@garavel.com / admin1234")
            print("  - User 1: user1@test.com / test1234")
            print("  - User 2: user2@test.com / test1234")
            print("  - User 3: user3@test.com / test1234")

        except Exception as e:
            await db.rollback()
            print(f"\n❌ Error during seeding: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(seed_all())
