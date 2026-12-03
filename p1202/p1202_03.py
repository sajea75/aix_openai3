"""
브라우저 저장 이미지 전용 AI 여행지 정밀 분석 시스템 (Visual Studio + OpenAI Vision)
- 오류 방지 1: 실행 시 Windows 파일 선택 창이 최상단에 자동 팝업 (경로·파일명 오타 원천 차단)
- 오류 방지 2: .jpg, .png, .webp, .jfif 등 모든 브라우저 저장 이미지를 표준 JPEG로 자동 변환
- 오류 방지 3: Visual Studio 작업 경로 불일치 해결 (__file__ 기준 절대경로 사용)
- 오류 방지 4: OpenAI SDK 신·구버전(parse) 자동 호환 및 Pydantic 4대 항목 고정 출력
"""

import os
import sys
import io
import json
import base64
from pathlib import Path
from typing import List, Optional

# Windows Visual Studio 콘솔 한글 깨짐 방지
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 필수 패키지 설치 여부 자동 점검
try:
    from PIL import Image, ImageOps
    from pydantic import BaseModel, Field
    from openai import OpenAI
except ImportError as import_err:
    print("\n[필수 패키지 누락 오류]")
    print(f"상세 내용: {import_err}")
    print("Visual Studio 하단 터미널에 아래 명령어를 복사해 실행한 뒤 다시 시작하세요:")
    print("pip install --upgrade openai pydantic pillow python-dotenv")
    sys.exit(1)

# python-dotenv 안전 로드
try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


# ==============================================================================
# 1. 기본 경로 및 환경 설정 (Visual Studio 경로 오류 원천 차단)
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
MODEL_NAME = "gpt-4o"

# 결과 파일 저장 경로 (현재 .py 파일과 동일한 폴더에 자동 저장)
OUTPUT_TXT_PATH = BASE_DIR / "travel_analysis_report.txt"
OUTPUT_JSON_PATH = BASE_DIR / "travel_analysis_report.json"

# .env 파일 자동 탐색 (스크립트 폴더 -> 현재 작업 폴더 순)
if load_dotenv is not None:
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file)
    else:
        load_dotenv()


# ==============================================================================
# 2. Pydantic 정밀 분석 스키마 (4대 항목 고정 포맷)
# ==============================================================================
class DestinationInfo(BaseModel):
    official_name: str = Field(description="여행지 공식 명칭 (예: 경주 불국사)")
    location_address: str = Field(description="국가, 시/도, 시/군/구 및 상세 주소")
    heritage_or_category: str = Field(description="여행지 유형 및 유네스코/문화재 지정 현황")
    confidence_score: int = Field(description="사진 기반 장소 판별 신뢰도 (0~100 정수)")
    identification_evidence: List[str] = Field(
        description="사진 속에서 장소를 특정한 시각적 근거 2~4가지"
    )


class PhotoDescription(BaseModel):
    composition_and_angle: str = Field(description="촬영 구도, 시점, 프레임 구성 분석")
    main_subjects: str = Field(description="사진 속 핵심 건축물, 자연물, 인물 등 주요 피사체 상세 묘사")
    season_weather_time: str = Field(description="사진에서 추정되는 계절, 날씨, 시간대 및 시각적 근거")
    color_and_atmosphere: str = Field(description="전체 색감, 빛의 방향, 현장 분위기 묘사")
    notable_details: List[str] = Field(description="놓치기 쉬운 건축 디테일이나 배경 포인트 2~3가지")


class AdditionalTravelInfo(BaseModel):
    historical_cultural_background: str = Field(description="역사적 배경과 문화·건축적 가치 요약")
    must_see_highlights: List[str] = Field(description="대표 볼거리 및 국보/핵심 포토스팟 목록")
    practical_visitor_data: List[str] = Field(
        description="입장료, 계절별 관람시간, 주차 정보, 권장 소요시간 등 실용 정보"
    )
    recommended_nearby_course: List[str] = Field(description="함께 묶기 좋은 인근 연계 여행 코스")
    best_visit_and_photo_tips: List[str] = Field(description="최적 방문 시기, 혼잡 회피 팁, 사진 촬영 노하우")


class VerificationCheck(BaseModel):
    uncertain_elements: List[str] = Field(
        description="사진만으로 100% 단정할 수 없는 요소 (정확한 촬영 날짜, 현재 보수 여부 등)"
    )
    pre_visit_checklist: List[str] = Field(
        description="실제 방문 전 공식 홈페이지나 현장에서 반드시 재확인해야 할 항목"
    )
    suggested_follow_up_questions: List[str] = Field(
        description="이 여행지에 대해 이어서 탐색하면 좋은 심화 질문 3가지"
    )


class TravelAnalysisReport(BaseModel):
    destination: DestinationInfo
    photo_description: PhotoDescription
    additional_info: AdditionalTravelInfo
    verification_check: VerificationCheck


# ==============================================================================
# 3. 브라우저 저장 이미지 선택 및 표준 JPEG 자동 변환 모듈
# ==============================================================================
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp", ".gif"}


def select_saved_image_file() -> Path:
    """
    Windows 파일 선택 창을 최상단에 띄워 브라우저에서 저장한 사진을 클릭으로 선택합니다.
    기본 시작 폴더는 '다운로드' 폴더이며, 어느 폴더에 저장했든 선택할 수 있습니다.
    """
    downloads_dir = Path.home() / "Downloads"
    initial_dir = str(downloads_dir if downloads_dir.exists() else BASE_DIR)

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        # Visual Studio 창 뒤로 숨지 않도록 최상단 고정
        root.attributes("-topmost", True)

        print("[대기] 파일 선택 창이 열렸습니다. 브라우저에서 저장한 여행 사진을 선택해 주세요...")
        selected_path = filedialog.askopenfilename(
            title="브라우저에서 저장한 여행 사진 선택",
            initialdir=initial_dir,
            filetypes=[
                ("모든 이미지 파일", "*.jpg *.jpeg *.png *.webp *.jfif *.bmp *.gif"),
                ("모든 파일", "*.*"),
            ],
        )
        root.destroy()

        if selected_path:
            return Path(selected_path)
        raise FileNotFoundError("파일 선택이 취소되었습니다. 다시 실행해 사진을 선택해 주세요.")

    except FileNotFoundError:
        raise
    except Exception:
        # GUI 창을 띄울 수 없는 특수 환경일 경우 코드 폴더 내 이미지 자동 탐색
        for candidate in BASE_DIR.iterdir():
            if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS:
                print(f"[자동 탐색] 폴더 내 이미지 발견: {candidate.name}")
                return candidate

        manual_input = input("분석할 이미지 파일의 전체 경로를 붙여넣고 Enter를 누르세요: ").strip().strip('"')
        manual_path = Path(manual_input)
        if not manual_path.exists():
            raise FileNotFoundError(f"지정한 파일을 찾을 수 없습니다: {manual_path}")
        return manual_path


def convert_image_to_safe_data_url(image_path: Path, max_side: int = 2048) -> str:
    """
    브라우저에서 저장한 이미지(.jfif, .webp, .png 등)의 회전 정보를 보정하고
    OpenAI Vision API가 100% 인식하는 표준 RGB JPEG Base64 문자열로 변환합니다.
    """
    if not image_path.exists():
        raise FileNotFoundError(f"이미지 파일이 존재하지 않습니다: {image_path}")

    with Image.open(image_path) as raw_img:
        # 스마트폰/인스타그램 세로 사진 회전 정보 자동 보정
        img = ImageOps.exif_transpose(raw_img)

        # 투명 배경(PNG/WEBP 등)을 흰색 배경 RGB로 안전 변환
        if img.mode in ("RGBA", "LA", "P"):
            rgba_img = img.convert("RGBA")
            background = Image.new("RGB", rgba_img.size, (255, 255, 255))
            background.paste(rgba_img, mask=rgba_img.split()[3])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # 초대용량 사진일 경우 비율을 유지하며 2048px 이내로 리사이징 (전송 오류 방지)
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=90, optimize=True)
        encoded_bytes = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return f"data:image/jpeg;base64,{encoded_bytes}"


# ==============================================================================
# 4. OpenAI API 키 확인 및 Vision 정밀 분석 실행
# ==============================================================================
SYSTEM_PROMPT = """
당신은 대한민국 문화유산·관광 데이터 전문가이자 컴퓨터 비전 사진 분석가입니다.
사용자가 제공한 여행 사진을 시각적 증거 중심으로 정밀 분석하고, 반드시 한국어로 체계적인 보고서를 작성하세요.

[엄격한 분석 원칙]
1. 사진에 실제로 보이는 시각적 요소(건축 양식, 석탑, 단청, 식생, 구도, 빛)를 근거로 장소를 판별하세요.
2. 사진만으로 100% 확인되지 않는 정보(정확한 촬영 날짜, 현재 시점 보수공사 여부, 최신 임시 휴관 등)는 절대 단정하지 말고 반드시 [추가 확인] 항목에 분리 기재하세요.
3. 방문 정보(입장료, 관람시간, 주차 등)는 구체적이고 실용적으로 작성하되, 변동 가능성이 있는 항목은 방문 전 재확인 대상임을 명시하세요.
4. 모든 항목은 간결하고 전문적인 문체로 오타 없이 작성하세요.
"""


def get_openai_api_key() -> str:
    """환경변수 또는 .env에서 API 키를 읽고, 없으면 콘솔 입력을 통해 안전하게 받습니다."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key:
        return api_key

    print("\n[안내] .env 파일에서 OPENAI_API_KEY를 찾지 못했습니다.")
    print(f"매번 입력하지 않으려면 '{BASE_DIR / '.env'}' 파일에 OPENAI_API_KEY=sk-... 형태로 저장하세요.")
    entered_key = input("지금 바로 실행할 OpenAI API 키를 붙여넣고 Enter를 누르세요: ").strip()
    if not entered_key:
        raise EnvironmentError("OpenAI API 키가 입력되지 않아 분석을 종료합니다.")
    return entered_key


def analyze_travel_image(image_data_url: str, filename_hint: Optional[str] = None) -> TravelAnalysisReport:
    """OpenAI Vision + Pydantic Structured Outputs로 이미지를 정밀 분석합니다."""
    api_key = get_openai_api_key()
    client = OpenAI(api_key=api_key)

    user_prompt = (
        "첨부된 여행 이미지를 다음 4가지 구조에 맞춰 구체적이고 상세한 데이터 기반으로 분석해 주세요.\n"
        "1. [ 여행지 장소 ]\n"
        "2. [ 사진 설명 ]\n"
        "3. [ 여행지 추가정보 ]\n"
        "4. [ 추가 확인 ]\n"
    )
    if filename_hint:
        user_prompt += f"\n(참고용 파일명: '{filename_hint}' — 단, 반드시 실제 사진 속 시각적 근거를 최우선으로 판별하세요.)"

    # OpenAI Python SDK 신·구버전 모두 오류 없이 동작하도록 자동 분기
    parse_method = (
        client.chat.completions.parse
        if hasattr(client.chat.completions, "parse")
        else client.beta.chat.completions.parse
    )

    response = parse_method(
        model=MODEL_NAME,
        temperature=0.2,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_data_url,
                            "detail": "high",
                        },
                    },
                ],
            },
        ],
        response_format=TravelAnalysisReport,
    )

    message = response.choices[0].message
    if getattr(message, "refusal", None):
        raise ValueError(f"모델이 분석 요청을 거절했습니다: {message.refusal}")

    return message.parsed


# ==============================================================================
# 5. 4대 섹션 보고서 출력 및 파일 저장
# ==============================================================================
def format_report_text(report: TravelAnalysisReport, source_filename: str) -> str:
    """요청하신 4대 섹션 형식에 맞춰 가독성 높은 최종 보고서를 생성합니다."""
    d = report.destination
    p = report.photo_description
    a = report.additional_info
    v = report.verification_check

    def bullet_lines(items: List[str]) -> str:
        return "\n".join(f"  - {item}" for item in items)

    sections = [
        f"※ 분석 대상 이미지 파일: {source_filename}",
        "============================================================",
        "[ 여행지 장소 ]",
        "============================================================",
        f"• 공식 명칭: {d.official_name}",
        f"• 위치/주소: {d.location_address}",
        f"• 지정/유형: {d.heritage_or_category}",
        f"• 판별 신뢰도: {d.confidence_score}%",
        "• 시각적 판별 근거:",
        bullet_lines(d.identification_evidence),
        "",
        "============================================================",
        "[ 사진 설명 ]",
        "============================================================",
        f"• 촬영 구도 및 시점: {p.composition_and_angle}",
        f"• 주요 피사체 묘사: {p.main_subjects}",
        f"• 추정 계절/시간대/날씨: {p.season_weather_time}",
        f"• 색감 및 분위기: {p.color_and_atmosphere}",
        "• 세부 관찰 포인트:",
        bullet_lines(p.notable_details),
        "",
        "============================================================",
        "[ 여행지 추가정보 ]",
        "============================================================",
        f"• 역사·문화적 배경: {a.historical_cultural_background}",
        "• 핵심 볼거리 및 포토스팟:",
        bullet_lines(a.must_see_highlights),
        "• 방문 실용 데이터 (입장료·관람시간·주차·소요시간):",
        bullet_lines(a.practical_visitor_data),
        "• 추천 연계 여행 코스:",
        bullet_lines(a.recommended_nearby_course),
        "• 최적 방문 시기 및 촬영 팁:",
        bullet_lines(a.best_visit_and_photo_tips),
        "",
        "============================================================",
        "[ 추가 확인 ]",
        "============================================================",
        "• 사진만으로 확정 불가한 항목:",
        bullet_lines(v.uncertain_elements),
        "• 방문 전 필수 현장 체크리스트:",
        bullet_lines(v.pre_visit_checklist),
        "• 이어서 탐색할 추천 질문:",
        bullet_lines(v.suggested_follow_up_questions),
        "============================================================",
    ]
    return "\n".join(sections)


def save_results(report: TravelAnalysisReport, formatted_text: str) -> None:
    """분석 결과를 TXT 보고서와 JSON 구조화 데이터 파일로 동시 저장합니다."""
    OUTPUT_TXT_PATH.write_text(formatted_text, encoding="utf-8")
    OUTPUT_JSON_PATH.write_text(
        json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ==============================================================================
# 6. 메인 실행부
# ==============================================================================
def main() -> None:
    print(">>> AI 여행지 이미지 정밀 분석 시스템 (v2)을 시작합니다...\n")

    try:
        # 1단계: 파일 선택 창에서 브라우저로 저장한 사진 클릭
        image_path = select_saved_image_file()
        print(f"[1/3] 선택된 파일: {image_path}")

        # 2단계: 확장자·회전·용량 자동 표준화 (JPEG Base64)
        image_data_url = convert_image_to_safe_data_url(image_path)
        print("[2/3] 이미지 표준화 및 Base64 변환 완료")

        # 3단계: OpenAI Vision 고해상도 분석 실행
        print("[3/3] OpenAI Vision 정밀 분석 중입니다. 잠시만 기다려 주세요...\n")
        report = analyze_travel_image(image_data_url, filename_hint=image_path.stem)

        formatted_output = format_report_text(report, source_filename=image_path.name)
        print(formatted_output)

        save_results(report, formatted_output)
        print(f"\n[저장 완료] 텍스트 보고서: {OUTPUT_TXT_PATH}")
        print(f"[저장 완료] JSON 데이터 : {OUTPUT_JSON_PATH}")

    except Exception as exc:
        print(f"\n[오류 안내] {exc}")


if __name__ == "__main__":
    main()