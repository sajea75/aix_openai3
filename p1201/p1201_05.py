# 여행 검색
# 여행지를 입력하면
# 여행제목, 여행기관, 교통편, 일정, 이동시간, 식사장소, 여행장소
# pydantic Json형태로 리턴받아 출력하시오.
# 모더레이션도 포함해서 구현하시오. 

import json
import sys
from openai import OpenAI
from pydantic import BaseModel, Field

client = OpenAI()


# --- 세부 항목용 하위 Pydantic 모델 정의 ---
class TransportInfo(BaseModel):
    왕복_주요교통: str = Field(description="출발지(서울/수도권 기준)에서 목적지까지의 주요 이동 수단 및 노선")
    현지_이동수단: str = Field(description="현지 내 권장 이동 수단 (렌터카, 지하철 패스, 투어 버스 등)")
    예약_및_이용팁: str = Field(description="교통권 예약 시기, 패스 추천, 주차 또는 환승 팁")


class CourseSpot(BaseModel):
    시간대: str = Field(description="방문 시간대 (예: 09:30 ~ 11:30)")
    코스명: str = Field(description="방문 장소 또는 구간명")
    상세활동: str = Field(description="해당 장소에서 즐길 핵심 활동, 관람 포인트, 포토존 등")
    다음장소_이동방법: str = Field(description="다음 코스로 이동하는 수단 및 소요 시간")


class DaySchedule(BaseModel):
    일차: str = Field(description="일차 표기 (예: 1일차 - 서부 해안 감성 코스)")
    핵심테마: str = Field(description="해당 일차의 전체적인 동선 테마")
    추천코스: list[CourseSpot] = Field(description="오전부터 저녁까지 시간순으로 구성된 상세 여행 추천 코스")


class TravelDuration(BaseModel):
    목적지까지_소요시간: str = Field(description="출발지 기준 편도 이동 소요 시간")
    일평균_현지이동시간: str = Field(description="하루 일정 중 관광지 간 총 이동 시간 요약")
    구간별_상세이동: list[str] = Field(description="주요 거점 간 예상 이동 시간 리스트")


class MealPlace(BaseModel):
    식당명: str = Field(description="현지 인기 식당 또는 카페 이름")
    위치_권역: str = Field(description="식당이 위치한 세부 지역 (예: 애월읍, 해운대구 등)")
    대표메뉴_및_가격대: str = Field(description="시그니처 메뉴와 1인 기준 평균 가격대")
    방문팁: str = Field(description="웨이팅 시간, 예약 여부, 브레이크 타임 등 실용 정보")


class TourSpot(BaseModel):
    장소명: str = Field(description="관광 명소 이름")
    카테고리: str = Field(description="자연경관, 역사문화, 액티비티, 야경명소 등 분류")
    상세설명_및_포인트: str = Field(description="장소의 특징과 꼭 봐야 할 핵심 포인트")
    권장체류시간_및_운영정보: str = Field(description="평균 관람 소요 시간, 입장료 유무, 추천 방문 시간대")


# --- 최상위 메인 Pydantic 모델 ---
class DetailedTravelPlan(BaseModel):
    여행제목: str = Field(description="여행 기간, 핵심 컨셉, 지역 매력이 드러나는 구체적인 제목")
    여행기관: str = Field(description="주관 여행사/공공기관 및 추천 패키지·자유여행 상품 유형")
    교통편: TransportInfo = Field(description="왕복 및 현지 교통편 상세 정보")
    일정: list[DaySchedule] = Field(description="일차별 테마와 시간대별 추천 코스가 포함된 상세 일정표")
    이동시간: TravelDuration = Field(description="전체 및 구간별 이동 소요 시간 분석")
    식사장소: list[MealPlace] = Field(description="아침·점심·저녁·카페를 아우르는 상세 맛집 리스트")
    여행장소: list[TourSpot] = Field(description="핵심 방문지의 상세 가이드 리스트")


# --- 모더레이션(유해성 검사) 함수 ---
def check_moderation(text: str) -> bool:
    response = client.moderations.create(
        model="omni-moderation-latest",
        input=text,
    )
    result = response.results[0]
    if result.flagged:
        flagged_categories = [
            category
            for category, is_flagged in result.categories.model_dump().items()
            if is_flagged
        ]
        print(f"\n[모더레이션 차단] 부적절한 입력이 감지되었습니다. (사유: {', '.join(flagged_categories)})")
        return False
    return True


# --- 상세 여행 검색 함수 ---
def search_detailed_travel(destination: str) -> DetailedTravelPlan | None:
    if not check_moderation(destination):
        return None

    print("[모더레이션 통과] 시간대별 추천 코스와 상세 여행 데이터를 생성 중입니다...\n")

    completion = client.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": (
                    "당신은 15년 경력의 수석 여행 상품 기획자입니다. "
                    "사용자가 입력한 여행지에 대해 실제 여행사 프리미엄 상품 기획서 수준의 "
                    "구체적이고 체계적인 여행 정보를 작성하세요. "
                    "특히 '일정' 내의 '추천코스'는 동선이 꼬이지 않도록 지리적 인접성을 고려해 "
                    "시간대별로 상세히 설계하고, 식사장소와 여행장소에는 실제 도움이 되는 팁을 포함하세요."
                ),
            },
            {
                "role": "user",
                "content": f"'{destination}'에 대한 2박 3일 기준 상세 여행 계획과 추천 코스를 생성해 주세요.",
            },
        ],
        response_format=DetailedTravelPlan,
    )

    return completion.choices[0].message.parsed


# --- 메인 실행부 ---
if __name__ == "__main__":
    destination_input = input("상세 검색할 여행지를 입력하세요: ").strip()

    if not destination_input:
        print("여행지가 입력되지 않았습니다. 프로그램을 종료합니다.")
        sys.exit(1)

    plan = search_detailed_travel(destination_input)

    if plan:
        json_output = json.dumps(plan.model_dump(), ensure_ascii=False, indent=2)
        print("=== 상세 Pydantic JSON 출력 결과 ===")
        print(json_output)
