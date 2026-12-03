import os
from pathlib import Path
from dotenv import load_dotenv
# .env파일 읽어오기 : 같은폴더내에 있을때
# load_dotenv()


# 현재파일의 위치를 알려줌. : 다른폴더에 있을때 - 디장고에서 구현
BASE_DIR = Path(__file__).parent.parent
load_dotenv(BASE_DIR/'.env')

# 키를 가져옴
open_ai_key = os.getenv('open_ai_key')
ora_conn = os.getenv('ora_conn')
print('open ai key : ',open_ai_key)
print('ora_conn : ',ora_conn)