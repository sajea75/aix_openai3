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

# 2. input()
ingredients = input('냉장고 속에 있는 재료를 입력하세요. 쉼표로 구분 >>')

# 3. client생성
client = OpenAI(api_key=api_key)

# 4. 모델생성
started_at = time.perf_counter()
first_delta_at = None
pieces:list[str] = []
completed_response = None

# 이전데이터가 있는지 확인해서 있으면 이전데이터를 가지고 리턴
ASSISTANT_INSTRUCTIONS = (
'''당신은 요리 전문가입니다. 재료를 보고 요리제목,요리순서,대체재료 등을 알려주세요'''
)

# create 함수 생성 - int,float,str,bool
def create_turn(user_input:str,previous_id:str|None):
    request_options:dict[str,object] = {
        'model':'gpt-5.6',
        'instructions':ASSISTANT_INSTRUCTIONS,
        'input':user_input,
        'max_output_tokens':600
    }
    # 이전데이터가 있으면
    if previous_id is not None:
        request_options['previous_response_id'] = previous_id

    # 모델생성후 요청
    try:
        response = client.responses.create(**request_options)
    except Exception as e:
        print('에러코드 : ',e)

    if not response.output_text.strip():
        raise RuntimeError('응답이 없습니다.')

    return response