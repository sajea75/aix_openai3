import os
import time
from pathlib import Path
from dotenv import load_dotenv
import openai
from openai import OpenAI

# 1. 불러오기
load_dotenv()
api_key = os.getenv('open_ai_key')
print(api_key)

# 2. input입력
ingredients = input('해외여행지를 입력하세요.>> ').strip()


# 3. client 생성
client = OpenAI(api_key=api_key)
started_at = time.perf_counter() #시작시간
# 실시간 스트리밍 하기위한 변수사용
first_delta_at = None       # 첫글자가 얼만큼 시간이 걸렸는지 확인
pieces = []                 # pieces:list[str] = []  # 들어갈 타입 설명
completed_response = None   # open ai result 완료정보 확인변수
# 4. 모델요청
try:
    # response
    stream = client.responses.create(
        model='gpt-5.6-sol',
        instructions=(''' 당신은 해외여행 전문가입니다.
        여행지에 해당되는 관광코스와 일정을 알려주세요.
        [여행지],[여행지코스],[여행지설명],[일정]을 제안해주세요.
        '''),
        input = f'여행목적지 : {ingredients}',
        # max_output_tokens=1000,
        stream=True        # 스트리밍 형태로 전달함.
    )

    # stream 리턴 값에 이벤트필드 사용
    # response
    for event in stream:
        if event.type == 'response.output_text.delta':
            if first_delta_at is None: # 데이터 가져오는 시간을 체크하기 위해 추가
                first_delta_at = time.perf_counter() # 처음시간

            pieces.append(event.delta)           # 부분적인정보를 리스트에 저장
            print(event.delta,end='',flush=True) # 바로 출력
        elif event.type == 'response.completed':
            completed_response = event.response  # 완료정보를 저장
except Exception as e:
    print(f'에러코드 : {e}')

finished_at = time.perf_counter() # 종료시간

print()
# 완료정보를 받지 못할때 에러처리
print("completed_response ")
if completed_response is None:
    raise RuntimeError('response.completed 이벤트를 받지 못함')

# pieces에 list저장된 정보를 1개의 text파일로 저장
full_text = ''.join(pieces)

if not full_text.strip():
    raise RuntimeError('수집한 데이터가 없습니다.')

# 검색출력
print()
print(f'첫번째 출력된 시간 : {first_delta_at-started_at:.2f} 초')
print(f'전체 소요 시간 : {finished_at-started_at:.2f} 초')
print(f'수집한 전체 글자개수 : {len(full_text)} 개')
print(f'완료 이벤트 확인 : {completed_response.status == 'completed'}')