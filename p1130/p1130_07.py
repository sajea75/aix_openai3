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
ingredients = input('김치,양파.>> ').strip()

# 3. client 생성
client = OpenAI(api_key=api_key)

print("=" * 40)
print(" AI 냉장고 요리 추천 시스템 ")
print("=" * 40)

while True:
    ingredients_input = input(
        "\n냉장고 재료를 2개 이상 입력하세요 "
        "(예: 김치, 양파): "
    )

    # 쉼표를 기준으로 재료 분리
    ingredients = [
        item.strip()
        for item in ingredients_input.split(",")
        if item.strip()
    ]

    # 중복 재료 제거
    ingredients = list(dict.fromkeys(ingredients))

    # 재료가 2개 미만인 경우
    if len(ingredients) < 2:
        print("오류: 재료는 2개 이상 입력하셔야 합니다.")
        print("다시 입력해주세요.")
    else:
        break

# 입력한 재료를 문자열로 변환
ingredient_text = ", ".join(ingredients)

print("\n입력한 재료:", ingredient_text)
print("\nAI가 요리 메뉴를 추천하고 있습니다...")
print("-" * 40)

try:
    # OpenAI AI에 요리 추천 요청
    response = client.responses.create(
        model="gpt-6.2-astra",
        input=f"""
        당신은 전문 요리사 AI입니다.

        사용자가 냉장고에 가지고 있는 재료:
        {ingredient_text}

        위 재료를 활용하여 다음 내용을 한국어로 알려주세요.

        1. 추천 요리 이름 3개
        2. 가장 추천하는 요리
        3. 추가로 필요한 재료
        4. 재료의 양
        5. 조리 순서
        6. 조리 시간
        7. 초보자도 쉽게 따라 할 수 있는 요리 팁

        사용자가 입력한 재료를 최대한 활용해주세요.
        """
    )

    # AI 답변 출력
    print("\n[ AI 요리 추천 결과 ]\n")
    print(response.output_text)

except Exception as e:
    print("\nAI API 연결 또는 실행 중 오류가 발생했습니다.")
    print("오류 내용:", e)

print("\n" + "=" * 40)
print("AI 요리 추천 시스템 종료")
print("=" * 40)
