# 데이터분석 프로젝트 기획에 따른 단계별 추천을 해주는 프로그램을 구현하시오.
# 일기예보를 활용한 사업, 상권분석 프로젝트, 주식예측분석,추천프로그램, 건강관리 
# [프로젝트 제목],[기획의도],[4p분석],[실행방안]

# 냉장고안에 들어있는 재료를 입력해서
# 해당되는 요리를 추천받는 프로그램 구현

import os
from pathlib import Path
from dotenv import load_dotenv
import openai
from openai import OpenAI
import time

# 1. .env파일 불러오기
load_dotenv()
api_key = os.getenv('open_ai_key')

# 2. input입력 - 2개이상 입력하셔야 합니다.
# 재료를 2개 이상 입력하는 방법
message = input('데이터분석 프로젝트 기획제목을 입력하세요.>> ').strip()


# 3. client 생성
client = OpenAI(api_key=api_key)

# 시작시간체크
started_at = time.perf_counter() # 현재시간저장 : 시작시간

# 4. 모델요청
try:
    response = client.responses.create(
        model = 'gpt-5.6-sol',
        instructions='''당신은 기획 전문가입니다.
        [프로젝트 제목],[기획의도],[4p분석],[실행방안] 로 구분해서 프로젝트 기획 제안해주세요.
        ''',
        input = f'기획내용 : {message}',
        max_output_tokens=600
    )
except Exception as e:
    print('에러코드 : ',e)

result = response.output_text.strip()

finished_at = time.perf_counter() # 현재시간저장 : 종료시간  

# 5. 검색출력
print('[ 답변 ]')
print(result)
print('-'*50)
print(f'전체소요시간 : {finished_at-started_at:.2f}초')




# from module import *
# add()
# minus()

# import module
# module.add()
# module.minus()
