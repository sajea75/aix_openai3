# 이미지를 다음 형식으로 분석해 주세요.

# 1. 여행장소사진 입력
# [ 여행지 장소 ]
# [ 사진 설명 ]
# [ 여행지 추가정보 ]

# 2. 육아기록지, 병상기록지, 부동산계약서, 영수증처리
# 글자 부분을 출력

# 3. 요리재료 입력
# 요리 추천
# Pydantic 2개이상 요리추천 / 요리제목, 요리재료, 요리시간, 요리순서
# 모데레이션 활용

# 4. 기타
# 범죄현장  심리분석


# 이미지분석 - 이미지를 업로드 해서 어떤 이미지인지 분석하는 프로그램 구현
import os
import time
from pathlib import Path
from dotenv import load_dotenv
import openai
from openai import OpenAI

import base64
from urllib.parse import urlparse

# 1. 파일 불러오기
LAB_DIR = Path(__file__).resolve().parent
load_dotenv()
api_key = os.getenv('open_ai_key')

# 2. client생성
client = OpenAI(api_key=api_key)

#----------------------------------------------
# 모델 전달설정
model = 'gpt-5.6'
allowed_efforts = {'low','medium','high'} # 이미지품질
allowed_details = {'auto','low','high','original'} # 이미지분석난이도
max_image_bytes = 10*1024*1024  # 업로드 이미지 크기 10MB 

system_instructions = (
    "당신은 영수증 및 회계 증빙자료를 분석하는 전문 회계 담당자입니다. "
    "사용자가 제공한 영수증 이미지를 분석하여 영수증에 기재된 정보를 정확하게 추출합니다. "

    "다음 항목을 중점적으로 확인합니다. "
    "1. 상호명 및 사업자등록번호 "
    "2. 거래일자 및 거래시간 "
    "3. 품목명 "
    "4. 품목별 수량 "
    "5. 품목별 단가 "
    "6. 품목별 금액 "
    "7. 공급가액 "
    "8. 부가세 "
    "9. 할인금액 "
    "10. 총 결제금액 "
    "11. 결제수단 및 승인번호 "

    "영수증에 실제로 표시된 정보만 추출하며, "
    "확인할 수 없는 정보는 임의로 추측하거나 만들어내지 않습니다. "

    "품목별 수량, 단가, 금액을 구분하고 "
    "수량과 단가를 곱한 금액이 표시된 금액과 일치하는지 확인합니다. "

    "품목별 금액의 합계와 영수증에 표시된 총 결제금액을 비교합니다. "
    "금액이 일치하지 않으면 차이가 발생한 이유를 가능한 범위에서 설명합니다. "

    "숫자나 글자가 흐리거나 가려져 판독하기 어려운 경우 "
    "'확인 어려움'이라고 명확하게 표시합니다. "

    "금액은 원(KRW) 단위로 구분하여 표시하고, "
    "회계 처리에 적합하도록 정확하고 체계적으로 작성합니다."
)

analysis_prompt = '''
제공된 영수증 이미지를 분석하여 다음 형식으로 정보를 추출해 주세요.

[1. 영수증 기본정보]
- 상호명:
- 사업자등록번호:
- 거래일자:
- 거래시간:
- 영수증 종류:
- 결제수단:
- 승인번호:

[2. 품목별 상세내역]

각 품목을 다음 항목으로 구분하여 작성해 주세요.

| 번호 | 품목명 | 수량 | 단가 | 금액 |
|------|--------|------|------|------|
| 1 | 품목명 | 2 | 1,000원 | 2,000원 |
| 2 | 품목명 | 1 | 3,000원 | 3,000원 |

- 영수증에 표시된 모든 품목을 빠짐없이 추출합니다.
- 수량, 단가, 금액을 각각 구분합니다.
- 확인할 수 없는 항목은 '확인 어려움'으로 표시합니다.
- 품목이 여러 개인 경우 모든 품목을 작성합니다.

[3. 결제금액 및 세금정보]

- 품목별 금액 합계:
- 할인금액:
- 공급가액:
- 부가세:
- 봉사료:
- 총 결제금액:
- 실제 승인금액:

영수증에 해당 항목이 표시되지 않은 경우 '표시 없음'으로 작성합니다.

[4. 금액 검증]

다음 사항을 검증해 주세요.

- 품목별 수량 × 단가 = 품목별 금액인지 확인합니다.
- 품목별 금액의 합계를 계산합니다.
- 공급가액과 부가세의 합계가 총 결제금액과 일치하는지 확인합니다.
- 할인금액이 있는 경우 할인 전후 금액을 구분합니다.
- 계산 결과와 영수증에 표시된 금액이 다르면 차액을 표시합니다.

[5. 관찰 사실]

- 영수증 이미지에서 실제로 확인되는 정보만 작성합니다.
- 글자, 숫자, 금액 등 판독이 가능한 내용을 추출합니다.
- 흐리거나 잘려서 확인할 수 없는 정보는 '확인 어려움'이라고 표시합니다.

[6. 추가 확인]

- 정확한 분석을 위해 추가로 확인해야 하는 사항을 작성합니다.
- 영수증이 흐리거나 일부가 가려진 경우 해당 위치와 내용을 설명합니다.

주의사항:
1. 이미지에 없는 정보를 추측하지 마세요.
2. 계산한 금액과 영수증에 인쇄된 금액을 구분하세요.
3. 금액의 단위는 원(KRW)으로 표시하세요.
4. 확인되지 않은 정보는 임의로 채우지 마세요.
5. 최종 결제금액을 가장 명확하게 표시해 주세요.
'''.strip()

#----------------------------------------------
# 사용자 입력 체크
def validate_options(effort:str,detail:str) -> tuple[str,str]:
    normalized_effort = effort.strip().lower() # 'low','medium','high'   LOW
    normalized_detail = detail.strip().lower()

    if normalized_effort not in allowed_efforts:
        raise ValueError("'low','medium','high'중에 선택해 주세요. ")
    if normalized_detail not in allowed_details:
        raise ValueError("'auto','low','high','original' 중에 선택해 주세요. ")

    return normalized_effort, normalized_detail 

#-------------------------------------------------------------------

# api응답 추론 토큰 사용량 체크
def extract_reasoning_token(response:object) -> int:
    usage = getattr(response,'usage',None)  # api전체 사용량
    output_details = getattr(usage,'output_tokens_details',None) # 출력토큰 정보
    return getattr(output_details,'reasoning_tokens',0) or 0     # 추론에 사용된 토큰정보

#-------------------------------------------------------------------

# open ai 이미지 분석 전달
def analyze_image(image_source:str,effort:str,detail:str) -> tuple[str,float,int]:
    effort,detail = validate_options(effort,detail) # 입력정보체크
    started_at = time.perf_counter() # 시작시간

    # 모델정보전달 - open ai전달
    response = client.responses.create(
        model = model,
        reasoning={'effort':effort},   # 추론수준 - 정밀하게 추론할지
        instructions = system_instructions,
        input = [
            {
                'role':'user',
                'content':[
                    {'type': 'input_text','text':analysis_prompt},
                    {
                        'type':'input_image',
                        'image_url':image_source,
                        'detail':detail,            # 이미지분석 난이도
                    },
                ],
            }
        ],
        # 실습이미지에 대한 응답을 서버측 대화상태로 보관하지 않음.
        store = False
    )

    # 종료시간 - 시작시간 
    elapsed = time.perf_counter() - started_at    

    # 정상종료가 되지 않았으면 에러처리
    if response.status != 'completed':
        details = getattr(response,'incomplete_details',None)
        reason = getattr(details,'reason','모름')
        raise RuntimeError(f'응답이 완료되지 않았습니다.:{reason}')

    # 정상적인 결과
    result_text = response.output_text.strip()

    # 추론에 사용된 토큰 수
    reasoning_tokens = extract_reasoning_token(response)
    return result_text,elapsed,reasoning_tokens   # 추론결과,경과시간,토큰수


#----------------------------------------------------------
# 입력정보 : url 체크
def validate_web_url(image_url:str) -> str:
    cleaned_url = image_url.strip()    # 공백제거
    if any(charactor.isspace() for charactor in cleaned_url): # 공백확인
        raise ValueError('URL에는 공백을 포함할 수 없습니다.')

    parsed = urlparse(cleaned_url)  # urlparse : url 파싱하는 함수

    if parsed.scheme not in {'http','https'} or not parsed.netloc:
        raise ValueError('http,https로 시작하는 URL주소를 입력하세요.')

    return cleaned_url

#---------------------------------------------------
# 입력정보 : 로컬이미지 경로 체크
def resolve_local_path(raw_path:str) -> Path:
    cleaned_path = raw_path.strip().strip("")

    candidate = Path(cleaned_path).expanduser() # 실제 경로로 변환
    if not candidate.is_absolute(): # 절대경로인지 확인
        candidate = LAB_DIR / candidate
    return candidate.resolve()  # 절대경로로 변환해서 return

#-----------------------------------------------------------
# 이미지 파일 형식 체크
def detect_image_mime(image_bytes):
    # 파일 확장자가 제대로 되어 있는지 확인 jpg,png.webp 3가지
    # endwith('.jpg') -> .png
    if image_bytes.startswith(b"\xff\xd8\xff"):  # jpg:byte코드 시작
        return 'image/jpg'
    if image_bytes.startwith(b"\x89PNG\r\n\x1a\n"): # png
        return 'image/png'
    if (
        len(image_bytes) >=12
        and image_bytes.startwith(b"RIFF")
        and image_bytes[8:12] == b"WEBP"
    ):
        return 'image/webp'

    raise ValueError ('실제 형식이 jpg,png,webp가 아닙니다. 제대로 된 이미지를 등록해 주세요.')

#------------------------------------------------------------------
# Base64 파일변환 / open ai로 전달할 data변환해야 함.
def to_data_url(image_path:Path) -> str:
    image_size = image_path.stat().st_size   # 파일용량확인
    if image_size == 0:
        raise ValueError('빈 이미지 입니다.')
    if image_size > max_image_bytes:         # 10MB
        raise ValueError('최대 이미지 크기는 10MB입니다.')

    # 이미지 파일 바이너리 데이터 읽음
    image_byte = image_path.read_bytes()
    # 이미지 형식이 맞는지 확인 - jpg,png,webp
    mime_type = detect_image_mime(image_byte)
    # base64 인코딩
    encoded = base64.b64encode(image_byte).decode('ascii')

    # data:image/png;base64,didfaldfiejldfladfadf....
    return f'data:{mime_type};base64,{encoded}'

#---------------------------------------------------------
# 프로그램 시작
def main() -> None:
    try:
        mode = input('입력방식을 선택하세요.(url/file): ').strip().lower()
        effort = input(
            '추론수정을 선택하세요.(low/medium/high, 기본 medium): ').strip().lower()
        detail = input(
            '세부수준을 선택하세요.(auto/low/high/original, 기본 high): ').strip().lower()
        effort = effort or 'medium'
        detail = detail or 'high'

        # 이미지 링크 입력 / url 또는 file
        if mode == 'url':
            # http,https인지 확인, location 포함되어 있는지 확인
            image_source = validate_web_url(input('이미지 url입력 : '))
        elif mode == 'file':
            # 상대경로이면 절대경로로 변경, jpg,png,webp인지 체크
            image_path = resolve_local_path(input('로컬 이미지 경로입력 : '))
            # base64 변경
            image_source = to_data_url(image_path)
        else:
            raise ValueError('입력방식은 url 또는 file 만 가능합니다.')    

        # 모델 전달 - openai 데이터 전달 / 분석결과,경과시간,사용토큰수
        result,elapsed,reasoning_tokens = analyze_image(
            image_source = image_source,
            effort = effort,
            detail = detail,
        )

        # 출력부분 
        print()
        print('[ 분석결과 ]')
        print(result)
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

# 현재파일에서 시작하면 처음으로 main() 함수를 바로 시작해 줌.
# 실행한 위치의 이름이 __main__이면 main() 실행함.
if __name__ == '__main__':
    main()










#---------------------------------------------