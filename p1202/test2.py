import os
from dotenv import load_dotenv
import openai
from openai import OpenAI

load_dotenv()
api_key = os.getenv('open_ai_key')

client = OpenAI(api_key=api_key)
try:
    response = client.responses.create(
        model = 'gpt-5.6', # 사용할 모델
        instructions = "한국어로 친철하고 간결하게 답해줘요.",   #지시사항,규칙
        input = 'api 연결확인 환영문자를 짧게 작성해 주세요.'
    )
except Exception as e:
    print(e)

# 응답 결과 메세지
result = response.output_text.strip()     
print(response)