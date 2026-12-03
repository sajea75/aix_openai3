import base64
import io
import os
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image
from pydantic import BaseModel, Field

# 1. 파일 불러오기
LAB_DIR = Path(__file__).resolve().parent
load_dotenv()
api_key = os.getenv('open_ai_key')

# 기본 첨부 이미지 파일명 (같은 폴더에 위치)
DEFAULT_IMAGE_FILE = '다운로드 (1).jpg'

# 2. client 생성
client = OpenAI(api_key=api_key)

# ----------------------------------------------
# 모델 전달 설정
model = 'gpt-5.6'
allowed_efforts = {'low', 'medium', 'high'}
allowed_details = {'auto', 'low', 'high', 'original'}
max_image_bytes = 10 * 1024 * 1024  # 10MB

system_instructions = (
    "당신은 친절하고 전문적인 요리 연구가입니다. "
    "사용자가 제공한 요리 재료 이미지를 정확히 분석하여, "
    "해당 재료로 만들 수 있는 현실적이고 맛있는 요리를 최소 2개 이상 추천해 주세요. "
    "이미지에서 확인되지 않은 재료는 기본 양념(소금, 설탕, 식용유, 물 등) 외에는 최소한으로만 제안합니다."
)

analysis_prompt = (
    "이미지에 보이는 요리 재료들을 파악하고, "
    "이 재료들을 활용한 요리 추천을 2개 이상 작성해 주세요. "
    "각 요리는 요리제목, 요리재료, 요리시간, 요리순서를 포함해야 합니다."
)


# ----------------------------------------------
# Pydantic 출력 스키마 정의
class Recipe(BaseModel):
    title: str = Field(description="요리 제목")
    ingredients: list[str] = Field(description="사용되는 요리 재료 목록")
    cooking_time: str = Field(description="예상 요리 시간 (예: 약 25분)")
    steps: list[str] = Field(description="단계별 요리 순서")


class RecipeRecommendation(BaseModel):
    detected_ingredients: list[str] = Field(
        description="이미지에서 확인된 주요 요리 재료 목록"
    )
    recipes: list[Recipe] = Field(
        min_length=2,
        description="추천 요리 목록 (최소 2개 이상)",
    )


# ----------------------------------------------
# 모데레이션 체크 (이미지 + 텍스트 멀티모달 검사)
def check_moderation(image_source: str, text_prompt: str) -> None:
    moderation = client.moderations.create(
        model="omni-moderation-latest",
        input=[
            {"type": "text", "text": text_prompt},
            {"type": "image_url", "image_url": {"url": image_source}},
        ],
    )
    result = moderation.results[0]
    if result.flagged:
        flagged_categories = [
            cat for cat, is_flagged in result.categories.model_dump().items() if is_flagged
        ]
        raise ValueError(
            f"모데레이션 정책 위반이 감지되었습니다. (사유: {', '.join(flagged_categories)})"
        )


# ----------------------------------------------
# 이미지 화면 출력 (로컬 파일 / URL 모두 지원)
def show_image(mode: str, target: Path | str) -> None:
    try:
        if mode == 'file' and isinstance(target, Path):
            with Image.open(target) as img:
                img.show(title=target.name)
        elif mode == 'url' and isinstance(target, str):
            with urllib.request.urlopen(target, timeout=10) as resp:
                img_bytes = resp.read()
            with Image.open(io.BytesIO(img_bytes)) as img:
                img.show(title="입력 이미지")
    except Exception as e:
        print(f'[안내] 이미지 미리보기 창을 열지 못했습니다: {e}')


# ----------------------------------------------
# 사용자 입력 체크
def validate_options(effort: str, detail: str) -> tuple[str, str]:
    normalized_effort = effort.strip().lower()
    normalized_detail = detail.strip().lower()

    if normalized_effort not in allowed_efforts:
        raise ValueError("'low', 'medium', 'high' 중에 선택해 주세요.")
    if normalized_detail not in allowed_details:
        raise ValueError("'auto', 'low', 'high', 'original' 중에 선택해 주세요.")

    return normalized_effort, normalized_detail


# ----------------------------------------------
# API 응답 추론 토큰 사용량 체크
def extract_reasoning_token(response: object) -> int:
    usage = getattr(response, 'usage', None)
    output_details = getattr(usage, 'output_tokens_details', None)
    return getattr(output_details, 'reasoning_tokens', 0) or 0


# ----------------------------------------------
# OpenAI 이미지 분석 및 요리 추천 (Pydantic 적용)
def analyze_image(
    image_source: str, effort: str, detail: str
) -> tuple[RecipeRecommendation, float, int]:
    effort, detail = validate_options(effort, detail)
    started_at = time.perf_counter()

    # 1) 모데레이션 검사
    check_moderation(image_source=image_source, text_prompt=analysis_prompt)

    # 2) Pydantic 구조화 응답 요청
    response = client.responses.parse(
        model=model,
        reasoning={'effort': effort},
        instructions=system_instructions,
        input=[
            {
                'role': 'user',
                'content': [
                    {'type': 'input_text', 'text': analysis_prompt},
                    {
                        'type': 'input_image',
                        'image_url': image_source,
                        'detail': detail,
                    },
                ],
            }
        ],
        text_format=RecipeRecommendation,
        store=False,
    )

    elapsed = time.perf_counter() - started_at

    if response.status != 'completed':
        details = getattr(response, 'incomplete_details', None)
        reason = getattr(details, 'reason', '모름')
        raise RuntimeError(f'응답이 완료되지 않았습니다.: {reason}')

    parsed_result: RecipeRecommendation | None = response.output_parsed
    if parsed_result is None:
        raise RuntimeError('구조화된 요리 추천 결과를 생성하지 못했습니다.')

    reasoning_tokens = extract_reasoning_token(response)
    return parsed_result, elapsed, reasoning_tokens


# ----------------------------------------------
# 입력정보 : URL 체크
def validate_web_url(image_url: str) -> str:
    cleaned_url = image_url.strip()
    if any(character.isspace() for character in cleaned_url):
        raise ValueError('URL에는 공백을 포함할 수 없습니다.')

    parsed = urlparse(cleaned_url)
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        raise ValueError('http, https로 시작하는 URL 주소를 입력하세요.')

    return cleaned_url


# ----------------------------------------------
# 입력정보 : 로컬 이미지 경로 체크
def resolve_local_path(raw_path: str) -> Path:
    cleaned_path = raw_path.strip().strip('"').strip("'")
    candidate = Path(cleaned_path).expanduser()
    if not candidate.is_absolute():
        candidate = LAB_DIR / candidate
    resolved = candidate.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f'이미지 파일을 찾을 수 없습니다: {resolved}')
    return resolved


# ----------------------------------------------
# 이미지 파일 형식 체크
def detect_image_mime(image_bytes: bytes) -> str:
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return 'image/jpeg'
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return 'image/png'
    if (
        len(image_bytes) >= 12
        and image_bytes.startswith(b"RIFF")
        and image_bytes[8:12] == b"WEBP"
    ):
        return 'image/webp'

    raise ValueError('실제 형식이 jpg, png, webp가 아닙니다. 제대로 된 이미지를 등록해 주세요.')


# ----------------------------------------------
# Base64 파일 변환
def to_data_url(image_path: Path) -> str:
    image_size = image_path.stat().st_size
    if image_size == 0:
        raise ValueError('빈 이미지입니다.')
    if image_size > max_image_bytes:
        raise ValueError('최대 이미지 크기는 10MB입니다.')

    image_bytes = image_path.read_bytes()
    mime_type = detect_image_mime(image_bytes)
    encoded = base64.b64encode(image_bytes).decode('ascii')

    return f'data:{mime_type};base64,{encoded}'


# ----------------------------------------------
# 결과 출력 포맷팅
def print_recommendations(result: RecipeRecommendation) -> None:
    print('\n[ 확인된 재료 ]')
    print(', '.join(result.detected_ingredients))

    print('\n[요리추천]')
    for idx, recipe in enumerate(result.recipes, start=1):
        print(f'\n--- 추천 {idx} ---')
        print(f'[요리제목] {recipe.title}')
        print(f'[요리재료] {", ".join(recipe.ingredients)}')
        print(f'[요리시간] {recipe.cooking_time}')
        print('[요리순서]')
        for step_num, step in enumerate(recipe.steps, start=1):
            print(f'  {step_num}. {step}')


# ----------------------------------------------
# 프로그램 시작
def main() -> None:
    try:
        mode = input('입력방식을 선택하세요.(url/file, 기본 file): ').strip().lower() or 'file'
        effort = input(
            '추론수준을 선택하세요.(low/medium/high, 기본 medium): '
        ).strip().lower() or 'medium'
        detail = input(
            '세부수준을 선택하세요.(auto/low/high/original, 기본 high): '
        ).strip().lower() or 'high'

        if mode == 'url':
            image_url = validate_web_url(input('이미지 url 입력 : '))
            image_source = image_url
            show_image('url', image_url)
        elif mode == 'file':
            raw_path = input(
                f'로컬 이미지 경로 입력 (엔터 시 기본값: {DEFAULT_IMAGE_FILE}): '
            ).strip()
            image_path = resolve_local_path(raw_path or DEFAULT_IMAGE_FILE)
            image_source = to_data_url(image_path)
            show_image('file', image_path)
        else:
            raise ValueError('입력방식은 url 또는 file 만 가능합니다.')

        result, elapsed, reasoning_tokens = analyze_image(
            image_source=image_source,
            effort=effort,
            detail=detail,
        )

        print_recommendations(result)
        print('\n[ 모데레이션 검사 ]')
        print('통과 (안전한 이미지)')
        print('[ 추론수준 ]')
        print(effort)
        print('[ 이미지 세부수준 ]')
        print(detail)
        print('[ 소요시간 ]')
        print(f'{elapsed:.2f} 초')
        print('[ 추론토큰 ]')
        print(reasoning_tokens)

    except Exception as e:
        print(f'에러코드 : {e}')


if __name__ == '__main__':
    main()
