# 멀티턴
import os
import time
from pathlib import Path
from dotenv import load_dotenv
import openai
from openai import OpenAI

# 1. 파일불러오기
load_dotenv()
api_key = os.getenv('open_ai_key')
# print(api_key)

# 2. OpenAI 객체생성
client = OpenAI(api_key=api_key)

# instructions
ASSISTANT_INSTRUCTIONS = '''
당신은 요리 전문가입니다. 재료에 맞는 요리를 추천하고, 레시피를 단계별로 알려주세요.
요리제목, 재료, 조리시간, 조리방법, 대체 재료안내 등으로 알려주세요.
'''

#-------------------------------------------------------------------
# user_input:입력정보, previous_id : 이전 turn의 id(번호)
def create_turn(user_input,previous_id:str | None):
    request_options: dict = {
        'model': 'gpt-5.6-sol',
        'instructions': ASSISTANT_INSTRUCTIONS,
        'input': user_input,
        'max_output_tokens': 600,
    }
    # 이전 turn이 존재하면 previous_response_id를 추가
    if previous_id is not None:
        request_options['previous_response_id'] = previous_id
    # 스트리밍 요청
    try:
        response = client.responses.create(**request_options,stream=True)
    except Exception as e:
        print(f'에러코드 : {e}')
    # if not response.output_text.strip():
    #     raise RuntimeError('응답이 없습니다. 모델이 응답하지 않았습니다.')
    return response


# ---------------------------------------------------------------------
# [ 실행 ]
# 3. 입력
ingredients = input('재료를 입력하세요 (당근, 양파) >> ')

# 4. 실행
started_time = time.perf_counter() # 시간생성-시작시간.
first_delta_at = None # 첫번째 응답이 온 시간을 저장

# 스트리밍방식에서 저장
pieces:list[str] = []
completed_response = None # 최종 응답 저장, 마지막에 완료되었다는 정보를 보내주면 저장
completed_response2 = None # 최종 응답 저장, 마지막에 완료되었다는 정보를 보내주면 저장

first_response = create_turn(ingredients,previous_id = None)

print()
# 한번에 응답 받기
# print('[ 첫번째 응답 ]')
# print(first_response.output_text)
# print(f'첫번째 response_id : {first_response.id}')

# 스트리밍으로 응답 받기
for event in first_response:
    if event.type =='response.output_text.delta':
        if first_delta_at is None:
            first_delta_at = time.perf_counter() # 첫번째 응답이 온 시간
        pieces.append(event.delta)           # 부분적인정보를 리스트에 저장
        print(event.delta,end='',flush=True) # 바로 출력
    elif event.type == 'response.completed':
        completed_response = event.response  # 완료정보를 저장
        print(f'첫번째 response_id : {completed_response.id}')



#----------------------------------------------------------------------
# 5. 두번째 입력
print()
follow_up = input('추가 질문을 입력하세요.(재료추가 또는 재료 변경) >>')
second_response = create_turn(follow_up,previous_id = completed_response.id)

print()
# 스트리밍 응답 받기
for event in second_response:
    if event.type =='response.output_text.delta':
        pieces.append(event.delta)           # 부분적인정보를 리스트에 저장
        print(event.delta,end='',flush=True) # 바로 출력
    elif event.type == 'response.completed':
        completed_response2 = event.response  # 완료정보를 저장
        print(f'두번째 response_id : {completed_response2.id}')

finished_time = time.perf_counter() # 시간생성-종료시간.
#----------------------------------------------------------------------
# 6. 완료정보 확인
all_txt = ''.join(pieces)
print('전체 글자수 : ',len(all_txt))
print('첫번째 id : ',completed_response.id)
print('두번째 id : ',completed_response2.id)
print('첫번째 응답까지 걸린 시간 : ',first_delta_at-started_time)
print('실행시간 : ',finished_time-started_time)