
import os
import requests
import csv
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from openai import OpenAI

# ==========================================
# 1. API KEY 설정
# ==========================================
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not YOUTUBE_API_KEY:
    raise ValueError("YOUTUBE_API_KEY 환경변수가 없습니다.")

if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY 환경변수가 없습니다.")

client = OpenAI(api_key=OPENAI_API_KEY)

# ==========================================
# 2. 이번 달 날짜 설정 (한국 시간 기준)
# ==========================================
KST = ZoneInfo("Asia/Seoul")
now_kst = datetime.now(KST)

month_start_kst = now_kst.replace(
    day=1, hour=0, minute=0, second=0, microsecond=0
)

month_start_utc = month_start_kst.astimezone(timezone.utc)
now_utc = datetime.now(timezone.utc)

published_after = month_start_utc.isoformat().replace("+00:00", "Z")
published_before = now_utc.isoformat().replace("+00:00", "Z")

print("=" * 60)
print("이번 달 역사 스토리 유튜브 조회수 TOP 10")
print("=" * 60)
print("검색 시작:", month_start_kst.strftime("%Y-%m-%d"))
print("검색 종료:", now_kst.strftime("%Y-%m-%d"))
print()

# ==========================================
# 3. 검색어 목록
# ==========================================
search_keywords = [
    "역사 이야기",
    "한국사 역사",
    "세계사 역사",
    "history documentary"
]

# ==========================================
# 4. 유튜브 영상 검색
# ==========================================
video_ids = set()
video_info = {}

def search_youtube(keyword):
    url = "https://www.googleapis.com/youtube/v3/search"

    params = {
        "part": "snippet",
        "q": keyword,
        "type": "video",
        "maxResults": 50,
        "publishedAfter": published_after,
        "publishedBefore": published_before,
        "regionCode": "KR",
        "relevanceLanguage": "ko",
        "key": YOUTUBE_API_KEY
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()

    data = response.json()

    for item in data.get("items", []):
        video_id = item["id"].get("videoId")

        if not video_id:
            continue

        video_ids.add(video_id)

        snippet = item["snippet"]

        video_info[video_id] = {
            "title": snippet.get("title", ""),
            "channel": snippet.get("channelTitle", ""),
            "published": snippet.get("publishedAt", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}"
        }

# 검색어별 영상 검색
for keyword in search_keywords:
    print(f"검색 중: {keyword}")

    try:
        search_youtube(keyword)
    except Exception as e:
        print(f"검색 오류: {keyword} - {e}")

print()
print("검색된 영상 수:", len(video_ids))

# ==========================================
# 5. 영상 조회수 가져오기
# ==========================================
def get_video_statistics(ids):
    results = []

    # YouTube API는 한 번에 최대 50개 ID를 조회할 수 있음
    ids = list(ids)

    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]

        url = "https://www.googleapis.com/youtube/v3/videos"

        params = {
            "part": "statistics",
            "id": ",".join(chunk),
            "key": YOUTUBE_API_KEY
        }

        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()

        for item in data.get("items", []):
            video_id = item["id"]
            stats = item.get("statistics", {})

            info = video_info.get(video_id, {})

            results.append({
                "title": info.get("title", ""),
                "channel": info.get("channel", ""),
                "published": info.get("published", ""),
                "views": int(stats.get("viewCount", 0)),
                "url": info.get("url", "")
            })

    return results

# ==========================================
# 6. 조회수 순 정렬 및 TOP 10
# ==========================================
all_videos = get_video_statistics(video_ids)

all_videos.sort(
    key=lambda x: x["views"],
    reverse=True
)

top10 = all_videos[:10]

print()
print("=" * 60)
print("유튜브 역사 스토리 조회수 TOP 10")
print("=" * 60)

for rank, video in enumerate(top10, start=1):
    print(f"\n[{rank}위]")
    print("제목:", video["title"])
    print("채널:", video["channel"])
    print("조회수:", f'{video["views"]:,}회')
    print("게시일:", video["published"])
    print("영상:", video["url"])

# ==========================================
# 7. CSV 파일 저장
# ==========================================
filename = "history_youtube_top10.csv"

with open(filename, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)

    writer.writerow([
        "순위",
        "영상 제목",
        "채널명",
        "조회수",
        "게시일",
        "영상 URL"
    ])

    for rank, video in enumerate(top10, start=1):
        writer.writerow([
            rank,
            video["title"],
            video["channel"],
            video["views"],
            video["published"],
            video["url"]
        ])

print()
print("CSV 저장 완료:", filename)

# ==========================================
# 8. OpenAI AI 분석
# ==========================================
if top10:
    video_text = ""

    for rank, video in enumerate(top10, start=1):
        video_text += (
            f"{rank}위 | "
            f"제목: {video['title']} | "
            f"채널: {video['channel']} | "
            f"조회수: {video['views']:,} | "
            f"게시일: {video['published']}\n"
        )

    prompt = f"""
다음은 이번 달 검색된 역사 스토리 유튜브 영상 조회수 TOP 10이다.

데이터를 분석해 한국어로 다음 내용을 정리하시오.

1. 상위 10개 영상의 공통 주제
2. 인기 있는 역사 시대와 사건
3. 제목에서 발견되는 특징
4. 조회수가 높은 영상들의 콘텐츠 구성 특징
5. 새로운 역사 유튜브 채널에 추천할 영상 주제 5개
6. 추천 제목 10개
7. 영상 제작에 활용할 스토리 기획 방향

실제 데이터에 없는 정보는 사실처럼 만들어내지 마시오.

영상 데이터:
{video_text}
"""

    try:
        response = client.responses.create(
            model="gpt-5.5",
            input=prompt
        )

        print()
        print("=" * 60)
        print("OPENAI 역사 콘텐츠 AI 분석")
        print("=" * 60)
        print(response.output_text)

        # 분석 결과 저장
        with open(
            "history_youtube_ai_analysis.txt",
            "w",
            encoding="utf-8"
        ) as f:
            f.write(response.output_text)

        print()
        print("AI 분석 저장 완료: history_youtube_ai_analysis.txt")

    except Exception as e:
        print("OpenAI 분석 오류:", e)

else:
    print("검색 결과 영상이 없습니다.")

print()
print("=" * 60)
print("프로그램 실행 완료")
print("=" * 60)
