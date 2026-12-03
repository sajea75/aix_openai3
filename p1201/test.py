CACHE_POLICY_LINE = (
    "학습 목표와 활동은 직접 연결하고, 학생이 관찰 가능한 행동으로 목표를 작성합니다. "
    "활동은 도입, 탐구, 공유, 정리의 흐름을 따르며 학습자 수준과 수업 시간을 고려합니다. "
    "준비물은 학교에서 쉽게 구할 수 있는 것으로 제한하고 개인정보, 저작권, 신체 안전을 "
    "함께 점검합니다. 교사는 결과를 그대로 사용하지 않고 학급 상황에 맞게 검토합니다."
)

# 1024개 이상의 길이여야 등록이 가능함.
CACHE_REFERENCE = ""
for index in range(1,26):
    CACHE_REFERENCE += f'공통설계기준 : {index:02d}:{CACHE_POLICY_LINE}'
    print()

print(CACHE_REFERENCE)

# nlist = [1,2,3,4,5]
# print(nlist)
# print(*nlist)

# ndict = {'a':1,'b':2,'c':3}
# print(ndict)

# ndict2 = {**ndict}  # *nlist
# print(ndict2)

# ndict3 = ndict
# print(ndict3)