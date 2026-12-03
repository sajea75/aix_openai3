from urllib.parse import urlparse
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
print(LAB_DIR)
# C:\workspace\aix_openai\p1202\1.jpg


# cleaned_url = 'https://www.naver.com/1.jpg?id=aaa&pw=1111'
# parsed = urlparse(cleaned_url)

# print(parsed)
# ParseResult(
# scheme='https', 
# netloc='www.naver.com', 
# path='/1.jpg', params='', query='id=aaa&pw=1111', fragment='')





# # 숫자를 입력해서 합계를 계산하는 프로그램을 구현하시오.
# while True:
#     num1 = input('첫번째 숫자를 입력하세요.>> ')
#     if num1.isdigit():
#         num1 = int(num1)
#     else:
#         print('숫자만 입력 가능합니다.')
#         continue    

#     num2 = input('두번째 숫자를 입력하세요.>> ')
#     if num2.isdigit():
#         num2 = int(num2)
#     else:
#         print('숫자만 입력 가능합니다.')
#         continue
#     print(f'합계 : {num1+num2}')




# while True:
#     try:
#         num1 = int(input('첫번째 숫자를 입력하세요.>> '))
#         num2 = int(input('두번째 숫자를 입력하세요.>> '))
#         print(f'합계 : {num1+num2}')
#     except Exception as e:
#         print(f'숫자만 입력 가능합니다. {e}')