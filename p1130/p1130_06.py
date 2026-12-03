### 실시간 긴급의료조치를 단계별로 설명해줘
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
ingredients = input('의료에 대해 질문하시오.>> ').strip()

# 3. client 생성
client = OpenAI(api_key=api_key)

# * 실시간사용 변수지정
pieces = []                 
completed_response = None   
# 4. 모델요청
try:
    # response
    stream = client.responses.create(
        model='gpt-5.6-sol',
        instructions=(''' 당신은 긴급의료 관리 의사입니다.
        의료처치를 단계별로 알려주세요.
        '''),
        input = f'의료질문 : {ingredients}',
        # max_output_tokens=1000,
        stream=True        # 스트리밍 형태로 전달함.
    )
    # response에 대한 반복실행
    for event in stream:
        if event.type == 'response.output_text.delta':
            pieces.append(event.delta)           # 부분적인정보를 리스트에 저장
            print(event.delta,end='',flush=True) # 바로 출력
        elif event.type == 'response.completed':
            completed_response = event.response  # 완료정보를 저장
except Exception as e: 
    print(f'에러코드 : {e}')

print()
# pieces에 list저장된 정보를 1개의 text파일로 저장
full_text = ''.join(pieces)

# 검색출력
print()
print(f'수집한 전체 글자개수 : {len(full_text)} 개')
print('-'*40)
print(completed_response)