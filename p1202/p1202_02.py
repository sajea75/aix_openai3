# 1. 여행장소사진
# 2. 육아기록지, 병상기록지, 부동산계약서, 범죄현장
# 이미지 분석 프로그램을 구현하시오.
# system_instructions

# 이미지를 다음 형식으로 분석해 주세요.
# [ 여행지 장소]
# [ 사진 설명 ]
# [ 여행지 추가정보 ]
# [ 추가 확인 ]


import base64
import io
import json
import mimetypes
import os
import re
import sys
import webbrowser
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from html import escape
from pathlib import Path
from typing import List, Literal, Optional
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup
from PIL import Image
from pydantic import BaseModel, Field

# Windows 터미널 한글 깨짐 방지
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


# =========================================================
# 1. 5대 도메인 정의
# =========================================================
class AnalysisDomain(str, Enum):
    TRAVEL_PHOTO = "travel_photo"                  # 1. 여행장소사진
    CHILDCARE_RECORD = "childcare_record"          # 2. 육아기록지
    MEDICAL_RECORD = "medical_record"              # 3. 병상기록지
    REAL_ESTATE_CONTRACT = "real_estate_contract"  # 4. 부동산계약서
    CRIME_SCENE = "crime_scene"                    # 5. 범죄현장


DOMAIN_LABELS = {
    AnalysisDomain.TRAVEL_PHOTO: "여행장소사진",
    AnalysisDomain.CHILDCARE_RECORD: "육아기록지",
    AnalysisDomain.MEDICAL_RECORD: "병상기록지",
    AnalysisDomain.REAL_ESTATE_CONTRACT: "부동산계약서",
    AnalysisDomain.CRIME_SCENE: "범죄현장",
}


# =========================================================
# 2. 도메인별 공식 URL 자료 레지스트리
# =========================================================
@dataclass(frozen=True)
class OfficialReference:
    institution: str
    title: str
    url: str
    fallback_summary: str


@dataclass
class FetchedUrlResult:
    institution: str
    title: str
    url: str
    status: str           # "실시간 수집 성공" 또는 "내장 기준 폴백"
    http_code: str
    page_title: str
    extracted_content: str


DOMAIN_REFERENCE_URLS: dict[AnalysisDomain, List[OfficialReference]] = {
    AnalysisDomain.TRAVEL_PHOTO: [
        OfficialReference(
            institution="한국관광공사",
            title="열린관광 모두의 여행 (무장애 관광 기준)",
            url="https://access.visitkorea.or.kr/",
            fallback_summary="장애물 없는 관광 환경 기준: 경사로, 보행 노면 평탄도, 난간, 휠체어·유모차 접근성, 안내 표지판 가독성 점검.",
        ),
        OfficialReference(
            institution="한국관광공사",
            title="대한민국 구석구석 공식 관광정보",
            url="https://korean.visitkorea.or.kr/",
            fallback_summary="국내 공식 관광지 명칭, 행정구역 및 문화·자연 명소 기본 정보 대조 기준.",
        ),
        OfficialReference(
            institution="공공데이터포털",
            title="한국관광공사 국문 관광정보 서비스 OpenAPI",
            url="https://www.data.go.kr/data/15101578/openapi.do",
            fallback_summary="법정동코드 및 관광지 분류코드 기반 위치 메타데이터 교차 검증 연계.",
        ),
    ],
    AnalysisDomain.CHILDCARE_RECORD: [
        OfficialReference(
            institution="질병관리청·대한소아청소년과학회",
            title="소아청소년 성장도표 누리집",
            url="https://knhanes.kdca.go.kr/knhanes/grtcht/main.do",
            fallback_summary="국내 소아청소년 저신장·저체중·비만 및 정상 성장발달 백분위 평가 기준.",
        ),
        OfficialReference(
            institution="WHO (세계보건기구)",
            title="WHO Child Growth Standards",
            url="https://www.who.int/tools/child-growth-standards/standards",
            fallback_summary="월령별 신장·체중·두위 및 운동발달 이정표(Motor development milestones) 국제 표준.",
        ),
        OfficialReference(
            institution="미국 CDC",
            title="WHO Child Growth Standards Training",
            url="https://www.cdc.gov/growth-chart-training/hcp/training/who-child-growth-standards-training.html",
            fallback_summary="생후 24개월 미만 영유아 성장 모니터링 시 2백분위 미만·98백분위 초과 이상 지표 판별 참고.",
        ),
    ],
    AnalysisDomain.MEDICAL_RECORD: [
        OfficialReference(
            institution="NIH / NCBI StatPearls",
            title="SOAP Notes 임상 기록 표준",
            url="https://www.ncbi.nlm.nih.gov/books/NBK482263/",
            fallback_summary="Subjective(주호소·OLDCARTS), Objective(활력징후·검사치), Assessment(평가/상병), Plan(약물·처치·추적) 구조화 기준.",
        ),
        OfficialReference(
            institution="WHO (세계보건기구)",
            title="5 Moments for Medication Safety",
            url="https://www.who.int/publications/i/item/WHO-HIS-SDS-2019.4",
            fallback_summary="투약 시작·복용·추가·검토·중단 5대 시점 기준 약물명, 용량, 투여경로, 빈도, 알레르기 점검.",
        ),
        OfficialReference(
            institution="질병분류정보센터(KOICD)",
            title="한국표준질병사인분류(KCD) 조회",
            url="https://www.koicd.kr/",
            fallback_summary="국제질병분류(ICD) 기반 한국 표준 상병코드(KCD) 표기 일치 여부 대조 기준.",
        ),
    ],
    AnalysisDomain.REAL_ESTATE_CONTRACT: [
        OfficialReference(
            institution="법제처 국가법령정보센터",
            title="주택임대차보호법 본문",
            url="https://www.law.go.kr/LSW/lsInfoP.do?lsId=001248",
            fallback_summary="주거용 건물 적용 범위(제2조), 대항력(제3조), 확정일자·보증금 보호 및 임차인 불리 약정 무효 기준.",
        ),
        OfficialReference(
            institution="국토교통부",
            title="부동산거래관리시스템 주택 임대차계약 신고 안내",
            url="https://rtms.molit.go.kr/bbs/PtBbsLssBbsM.do",
            fallback_summary="주택 임대차 계약 신고서상 소재지, 보증금·차임, 계약기간, 당사자 인적사항 필수 항목 검증.",
        ),
        OfficialReference(
            institution="법무부·국토교통부",
            title="주택임대차표준계약서 서식",
            url="https://www.immigration.go.kr/bbs/moj/118/452786/download.do",
            fallback_summary="계약금·중도금·잔금 일정, 미납국세·확정일자 부여현황 확인, 수선의무 및 특약 필수 점검 기준.",
        ),
        OfficialReference(
            institution="대법원",
            title="대법원 인터넷등기소",
            url="https://www.iros.go.kr/",
            fallback_summary="계약서상 임대인과 등기부등본상 소유자 일치 여부, 근저당권·압류·신탁 권리관계 교차 확인 필수처.",
        ),
    ],
    AnalysisDomain.CRIME_SCENE: [
        OfficialReference(
            institution="경찰청 과학수사(KCSI)",
            title="KCSI 과학수사 감식 분야 표준 안내",
            url="https://www.kcsi.go.kr/kcsi/main/csiMenu.do",
            fallback_summary="지문, DNA, 족적·윤적, 혈흔형태 분석(크기·모양·위치), 화재 감식, 영상·문서 감정 분류 기준.",
        ),
        OfficialReference(
            institution="국립과학수사연구원(NFS)",
            title="국립과학수사연구원 공식 누리집",
            url="https://nfs.go.kr/",
            fallback_summary="법의학·유전자·독성·이화학·디지털 증거물 감정 의뢰 및 증거 연계성(Chain of Custody) 참고.",
        ),
        OfficialReference(
            institution="미국 NIST OSAC",
            title="ANSI/ASB Standard 159-24 현장 조사·재구성 기초 원칙",
            url="https://www.nist.gov/osac/standards-library/ansiasb-standard-159-24",
            fallback_summary="현장 보존, 객관적 관찰 기록, 가설과 사실의 분리 등 범죄현장 조사 및 재구성의 국제 기초 원칙.",
        ),
        OfficialReference(
            institution="미국 NIST OSAC",
            title="OSAC 2023-N-0002 현장 기록 절차 표준",
            url="https://www.nist.gov/document/osac-2023-n-0002-standard-scene-documentation-procedures-version-20",
            fallback_summary="현장 위치·구조물·경계·조명·기상 조건 및 원경/중경/근경 사진 기록의 객관성 유지 기준.",
        ),
    ],
}


# =========================================================
# 3. URL 자료 실시간 호출 및 파싱 엔진
# =========================================================
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}


def fetch_domain_urls(domain: AnalysisDomain, timeout: int = 7, max_chars: int = 350) -> List[FetchedUrlResult]:
    """해당 도메인의 공식 URL에 실제로 접속해 제목과 본문 핵심 내용을 불러옵니다."""
    results: List[FetchedUrlResult] = []
    refs = DOMAIN_REFERENCE_URLS[domain]

    print(f"\n[{DOMAIN_LABELS[domain]}] 공식 URL {len(refs)}건 불러오는 중...")
    for idx, ref in enumerate(refs, 1):
        print(f"  ({idx}/{len(refs)}) 접속 중: {ref.url}")
        http_code = "연결실패"
        page_title = ref.title
        extracted_text = ""
        status = "내장 기준 폴백"

        try:
            resp = requests.get(ref.url, headers=REQUEST_HEADERS, timeout=timeout)
            http_code = str(resp.status_code)
            content_type = resp.headers.get("Content-Type", "").lower()

            if resp.status_code == 200 and "text/html" in content_type:
                resp.encoding = resp.apparent_encoding or "utf-8"
                soup = BeautifulSoup(resp.text, "html.parser")

                if soup.title and soup.title.get_text(strip=True):
                    page_title = re.sub(r"\s+", " ", soup.title.get_text(" ", strip=True))

                # 메타 설명 추출 우선 시도
                meta_desc = ""
                meta_tag = soup.find("meta", attrs={"name": re.compile("description", re.I)})
                if meta_tag and meta_tag.get("content"):
                    meta_desc = re.sub(r"\s+", " ", str(meta_tag["content"])).strip()

                for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
                    tag.decompose()

                body_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
                combined = f"{meta_desc} | {body_text}".strip(" |") if meta_desc else body_text

                if len(combined) >= 40:
                    extracted_text = combined[:max_chars] + ("..." if len(combined) > max_chars else "")
                    status = "실시간 수집 성공"
            elif resp.status_code == 200:
                status = f"문서/파일 응답({content_type.split(';')[0]}) -> 내장 요약 사용"
        except requests.RequestException as exc:
            http_code = type(exc).__name__

        if not extracted_text:
            extracted_text = ref.fallback_summary

        results.append(
            FetchedUrlResult(
                institution=ref.institution,
                title=ref.title,
                url=ref.url,
                status=status,
                http_code=http_code,
                page_title=page_title,
                extracted_content=extracted_text,
            )
        )

    return results


def fetch_optional_openapi_text(domain: AnalysisDomain, keyword: Optional[str] = None) -> str:
    """TOUR_API_KEY 또는 LAW_API_OC가 설정된 경우 실시간 공공 OpenAPI 데이터도 함께 수집합니다."""
    blocks: List[str] = []

    # 1) 한국관광공사 TourAPI (여행장소사진 + TOUR_API_KEY 설정 시)
    tour_key = unquote(os.getenv("TOUR_API_KEY", "").strip())
    if domain == AnalysisDomain.TRAVEL_PHOTO and tour_key and keyword:
        try:
            resp = requests.get(
                "https://apis.data.go.kr/B551011/KorService1/searchKeyword1",
                params={
                    "serviceKey": tour_key,
                    "MobileOS": "ETC",
                    "MobileApp": "FactImageAnalyzer",
                    "_type": "json",
                    "keyword": keyword,
                    "numOfRows": 2,
                    "pageNo": 1,
                },
                timeout=7,
            )
            items = resp.json().get("response", {}).get("body", {}).get("items", {}).get("item", [])
            if isinstance(items, dict):
                items = [items]
            if items:
                lines = [f"[TourAPI 실시간 조회 결과 - '{keyword}']"]
                for it in items:
                    lines.append(f"- {it.get('title', '')} | 주소: {it.get('addr1', '')} {it.get('addr2', '')}")
                blocks.append("\n".join(lines))
        except Exception as exc:
            blocks.append(f"[TourAPI 조회 실패] {exc}")

    # 2) 법제처 국가법령정보 OpenAPI (LAW_API_OC 설정 시)
    law_oc = os.getenv("LAW_API_OC", "").strip()
    law_map = {
        AnalysisDomain.REAL_ESTATE_CONTRACT: "주택임대차보호법",
        AnalysisDomain.MEDICAL_RECORD: "의료법",
        AnalysisDomain.CRIME_SCENE: "형사소송법",
    }
    if law_oc and domain in law_map:
        law_name = law_map[domain]
        try:
            resp = requests.get(
                "https://www.law.go.kr/DRF/lawSearch.do",
                params={"OC": law_oc, "target": "law", "type": "JSON", "query": law_name, "display": 3},
                timeout=7,
            )
            laws = resp.json().get("LawSearch", {}).get("law", [])
            if isinstance(laws, dict):
                laws = [laws]
            if laws:
                top = laws[0]
                blocks.append(
                    f"[국가법령정보 OpenAPI 실시간 조회] {top.get('법령명한글')} "
                    f"(시행일자: {top.get('시행일자')}, 법령일련번호 MST: {top.get('법령일련번호')})"
                )
        except Exception as exc:
            blocks.append(f"[국가법령정보 API 조회 실패] {exc}")

    return "\n\n".join(blocks)


# =========================================================
# 4. system_instructions 동적 조립
# =========================================================
COMMON_FACT_PROTOCOL = """
[공통 사실 기반 분석 프로토콜 - 절대 준수]
1. 이미지 내 픽셀·문자·수치로 직접 확인되는 내용만 observed_facts에 기록한다.
2. 빛 반사, 악필, 저해상도, 잘림 등으로 불명확한 내용은 절대 추측하지 말고 unverifiable_items에 분리 기록한다.
3. 모든 리스크 판단은 아래 주입된 공식 URL 자료의 기준과 출처를 근거로 제시한다.
4. 주민등록번호·전화번호·계좌번호 등 민감정보는 뒷자리를 마스킹(예: 900101-*******)한다.
5. 의학적 최종 진단, 법률 효력 단정, 범인 특정은 금지하며 객관적 검증 포인트만 제시한다.
""".strip()

DOMAIN_SPECIFIC_RULES: dict[AnalysisDomain, str] = {
    AnalysisDomain.TRAVEL_PHOTO: "[도메인: 여행장소사진] 표지판 OCR, 건축양식·식생, 그림자 기반 시간대·계절 단서, 한국관광공사 무장애(경사로·노면·난간) 접근성을 사실 기반으로 분석하라.",
    AnalysisDomain.CHILDCARE_RECORD: "[도메인: 육아기록지] 수유량(ml)·수면시간·배변/배뇨 횟수 및 성상·체온(℃)을 시간순 구조화하고, 38.0℃ 이상 발열·탈수·혈변 의심 기록을 경고하라.",
    AnalysisDomain.MEDICAL_RECORD: "[도메인: 병상기록지] SOAP(S·O·A·P) 구조로 활력징후·검사치·상병코드·처방약을 분리하고, WHO 투약 안전 기준과 악필 판독 불가 구간을 경고하라.",
    AnalysisDomain.REAL_ESTATE_CONTRACT: "[도메인: 부동산계약서] 주택임대차보호법·표준계약서 기준으로 소재지·금액·일정·날인 누락, 독소특약, 등기부등본 교차확인 필수 항목을 감사하라.",
    AnalysisDomain.CRIME_SCENE: "[도메인: 범죄현장] KCSI·NIST OSAC 기준으로 촬영 구도(원경/중경/근경), 침입·접촉·혈흔 외형 흔적, 객관적 시간 단서와 현장 보존 우선순위를 기록하라.",
}


def build_system_instruction(
    domain: AnalysisDomain,
    fetched_urls: List[FetchedUrlResult],
    openapi_text: str = "",
) -> str:
    url_lines = []
    for idx, item in enumerate(fetched_urls, 1):
        url_lines.append(
            f"{idx}. [{item.institution}] {item.title}\n"
            f"   - URL: {item.url}\n"
            f"   - 수집상태: {item.status} (HTTP {item.http_code})\n"
            f"   - 추출근거: {item.extracted_content}"
        )

    parts = [
        COMMON_FACT_PROTOCOL,
        DOMAIN_SPECIFIC_RULES[domain],
        "[실시간 불러온 공식 URL 사실 근거 자료]\n" + "\n".join(url_lines),
    ]
    if openapi_text:
        parts.append("[실시간 공공 OpenAPI 추가 데이터]\n" + openapi_text)

    return "\n\n".join(parts)


# =========================================================
# 5. OpenAI Vision 구조화 출력 스키마 (API 키 설정 시 실행)
# =========================================================
class ObservedFact(BaseModel):
    category: str = Field(..., description="사실 분류")
    fact_statement: str = Field(..., description="직접 확인된 객관적 사실")
    visual_evidence: str = Field(..., description="시각적 근거 위치 및 특징")
    confidence: Literal["high", "medium", "low"] = Field(..., description="판독 확신도")


class UnverifiableItem(BaseModel):
    item_name: str = Field(..., description="판독 불가 또는 누락 항목")
    reason: str = Field(..., description="판독 불가 사유")


class RiskOrAlert(BaseModel):
    severity: Literal["high", "medium", "low"] = Field(..., description="중요도")
    standard_reference: str = Field(..., description="적용 공식 기준명")
    reference_url: str = Field(..., description="근거 공식 URL")
    finding: str = Field(..., description="발견된 이상징후 또는 누락 리스크")
    recommended_verification: str = Field(..., description="권장 추가 확인 조치")


class ImageAnalysisReport(BaseModel):
    domain: str
    executive_summary: str
    image_quality_assessment: str
    observed_facts: List[ObservedFact]
    unverifiable_items: List[UnverifiableItem]
    risks_and_alerts: List[RiskOrAlert]
    actionable_next_steps: List[str]
    professional_disclaimer: str


def encode_image_to_data_url(image_source: str, max_side: int = 2048) -> str:
    if image_source.startswith(("http://", "https://")):
        resp = requests.get(image_source, headers=REQUEST_HEADERS, timeout=10)
        resp.raise_for_status()
        raw_bytes = resp.content
    else:
        path = Path(image_source)
        if not path.exists():
            raise FileNotFoundError(f"이미지 파일을 찾을 수 없습니다: {image_source}")
        raw_bytes = path.read_bytes()

    with Image.open(io.BytesIO(raw_bytes)) as img:
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


def run_openai_vision_analysis(
    image_source: str,
    domain: AnalysisDomain,
    system_instruction: str,
) -> ImageAnalysisReport:
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    data_url = encode_image_to_data_url(image_source)

    completion = client.beta.chat.completions.parse(
        model="gpt-4o",
        temperature=0.0,
        messages=[
            {"role": "system", "content": system_instruction},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"첨부된 {DOMAIN_LABELS[domain]} 이미지를 제공된 공식 URL 자료와 사실 프로토콜에 따라 정밀 분석하라.",
                    },
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                ],
            },
        ],
        response_format=ImageAnalysisReport,
    )
    report = completion.choices[0].message.parsed
    if report is None:
        raise RuntimeError("구조화된 분석 결과를 생성하지 못했습니다.")
    return report


# =========================================================
# 6. 터미널 출력 및 HTML/JSON 결과 저장·자동 열기
# =========================================================
def print_terminal_summary(
    domain: AnalysisDomain,
    fetched_urls: List[FetchedUrlResult],
    system_instruction: str,
    ai_report: Optional[ImageAnalysisReport] = None,
) -> None:
    print("\n" + "=" * 78)
    print(f" [실행 결과] 도메인: {DOMAIN_LABELS[domain]} ({domain.value})")
    print("=" * 78)

    print("\n[1] 불러온 공식 URL 자료 목록 및 추출 결과")
    for idx, item in enumerate(fetched_urls, 1):
        print(f"  {idx}. [{item.institution}] {item.title}")
        print(f"     - URL      : {item.url}")
        print(f"     - 상태     : {item.status} (HTTP {item.http_code})")
        print(f"     - 페이지명 : {item.page_title}")
        print(f"     - 추출내용 : {item.extracted_content}\n")

    print("[2] 자동 생성된 system_instructions (앞부분 미리보기)")
    print("-" * 78)
    preview = system_instruction[:900] + ("\n... (전체 내용은 저장된 HTML/JSON 파일 확인)" if len(system_instruction) > 900 else "")
    print(preview)
    print("-" * 78)

    if ai_report:
        print("\n[3] OpenAI Vision 사실 기반 이미지 분석 결과")
        print(f"  - 핵심 요약: {ai_report.executive_summary}")
        print(f"  - 이미지 품질: {ai_report.image_quality_assessment}")
        print("  - 관찰된 사실:")
        for f in ai_report.observed_facts:
            print(f"    * [{f.category}] {f.fact_statement} (근거: {f.visual_evidence} / 확신도: {f.confidence})")
        print("  - 판독 불가 / 누락 항목:")
        for u in ai_report.unverifiable_items:
            print(f"    * {u.item_name}: {u.reason}")
        print("  - 기준 대조 리스크:")
        for r in ai_report.risks_and_alerts:
            print(f"    * [{r.severity.upper()}] {r.standard_reference} - {r.finding} ({r.reference_url})")
    print("=" * 78)


def save_and_open_report(
    domain: AnalysisDomain,
    fetched_urls: List[FetchedUrlResult],
    system_instruction: str,
    ai_report: Optional[ImageAnalysisReport] = None,
) -> tuple[Path, Path]:
    out_dir = Path("analysis_outputs")
    out_dir.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = out_dir / f"{domain.value}_{ts}.json"
    html_path = out_dir / f"{domain.value}_{ts}.html"

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "domain": domain.value,
        "domain_label": DOMAIN_LABELS[domain],
        "fetched_urls": [asdict(u) for u in fetched_urls],
        "system_instructions": system_instruction,
        "image_analysis_report": ai_report.model_dump() if ai_report else None,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # HTML 카드 생성
    url_cards = "".join(
        f"""
        <div class="card">
          <div class="badge">{escape(u.status)} (HTTP {escape(u.http_code)})</div>
          <h3>[{escape(u.institution)}] {escape(u.title)}</h3>
          <p><strong>공식 URL:</strong> <a href="{escape(u.url)}" target="_blank">{escape(u.url)}</a></p>
          <p><strong>불러온 페이지 제목:</strong> {escape(u.page_title)}</p>
          <p><strong>추출된 사실 근거 내용:</strong> {escape(u.extracted_content)}</p>
        </div>
        """
        for u in fetched_urls
    )

    ai_section = ""
    if ai_report:
        facts_li = "".join(
            f"<li><strong>[{escape(f.category)}]</strong> {escape(f.fact_statement)} "
            f"<br><small>근거: {escape(f.visual_evidence)} (확신도: {escape(f.confidence)})</small></li>"
            for f in ai_report.observed_facts
        )
        alerts_li = "".join(
            f"<li><strong>[{escape(a.severity.upper())}] {escape(a.standard_reference)}</strong>: {escape(a.finding)} "
            f"(<a href='{escape(a.reference_url)}' target='_blank'>공식 근거</a>)</li>"
            for a in ai_report.risks_and_alerts
        ) or "<li>특이 리스크 없음</li>"

        ai_section = f"""
        <h2>3. OpenAI Vision 이미지 정밀 분석 결과</h2>
        <div class="card">
          <p><strong>핵심 요약:</strong> {escape(ai_report.executive_summary)}</p>
          <p><strong>이미지 품질:</strong> {escape(ai_report.image_quality_assessment)}</p>
          <h4>관찰된 사실</h4><ul>{facts_li}</ul>
          <h4>공식 기준 대조 리스크</h4><ul>{alerts_li}</ul>
          <p><small><strong>책임 한계 고지:</strong> {escape(ai_report.professional_disclaimer)}</small></p>
        </div>
        """

    html_doc = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <title>URL 사실 기반 분석 결과 - {escape(DOMAIN_LABELS[domain])}</title>
  <style>
    body {{ font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif; background: #f3f4f6; color: #111827; margin: 0; padding: 28px; }}
    .wrap {{ max-width: 960px; margin: 0 auto; background: #ffffff; padding: 28px 32px; border-radius: 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.08); }}
    h1 {{ margin-top: 0; border-bottom: 2px solid #2563eb; padding-bottom: 10px; }}
    h2 {{ margin-top: 28px; color: #1e3a8a; }}
    .card {{ border: 1px solid #e5e7eb; border-radius: 10px; padding: 16px; margin-bottom: 14px; background: #f9fafb; }}
    .badge {{ display: inline-block; background: #dbeafe; color: #1d4ed8; font-size: 12px; font-weight: bold; padding: 4px 10px; border-radius: 999px; margin-bottom: 8px; }}
    pre {{ background: #111827; color: #f9fafb; padding: 16px; border-radius: 8px; overflow-x: auto; white-space: pre-wrap; line-height: 1.5; font-size: 13px; }}
    a {{ color: #2563eb; word-break: break-all; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>사실 기반 이미지 분석 URL 자료 리포트 — {escape(DOMAIN_LABELS[domain])}</h1>
    <p><strong>생성 시각:</strong> {escape(payload['generated_at'])}</p>
    <h2>1. 실시간 불러온 공식 URL 자료 ({len(fetched_urls)}건)</h2>
    {url_cards}
    <h2>2. 자동 조립된 system_instructions 전문</h2>
    <pre>{escape(system_instruction)}</pre>
    {ai_section}
  </div>
</body>
</html>"""

    html_path.write_text(html_doc, encoding="utf-8")
    print(f"\n[파일 저장 완료]")
    print(f"  - JSON 결과: {json_path.resolve()}")
    print(f"  - HTML 리포트: {html_path.resolve()}")

    # 생성된 HTML 리포트를 기본 웹 브라우저로 자동 오픈
    try:
        webbrowser.open(html_path.resolve().as_uri())
        print("  - 웹 브라우저에서 결과 리포트를 자동으로 열었습니다.")
    except Exception:
        pass

    return json_path, html_path


# =========================================================
# 7. 메인 터미널 실행부
# =========================================================
def main() -> None:
    menu = {
        "1": AnalysisDomain.TRAVEL_PHOTO,
        "2": AnalysisDomain.CHILDCARE_RECORD,
        "3": AnalysisDomain.MEDICAL_RECORD,
        "4": AnalysisDomain.REAL_ESTATE_CONTRACT,
        "5": AnalysisDomain.CRIME_SCENE,
    }

    print("=" * 60)
    print(" 5대 도메인 공식 URL 자료 수집 & 사실 기반 이미지 분석기")
    print("=" * 60)
    print("  1. 여행장소사진   (한국관광공사 열린관광·구석구석·TourAPI)")
    print("  2. 육아기록지     (질병관리청·WHO·CDC 영유아 성장 표준)")
    print("  3. 병상기록지     (NIH SOAP·WHO 투약안전·KOICD 상병코드)")
    print("  4. 부동산계약서   (주택임대차보호법·국토부·표준계약서·등기소)")
    print("  5. 범죄현장       (경찰청 KCSI·국과수·미국 NIST OSAC)")
    print("  0. 전체 5개 도메인 URL 자료 한 번에 모두 불러오기")
    print("-" * 60)

    choice = input("실행할 번호를 입력하세요 (0~5): ").strip()

    if choice == "0":
        for dom in menu.values():
            fetched = fetch_domain_urls(dom)
            sys_inst = build_system_instruction(dom, fetched)
            print_terminal_summary(dom, fetched, sys_inst)
            save_and_open_report(dom, fetched, sys_inst)
        return

    if choice not in menu:
        print("잘못된 입력입니다. 0부터 5 사이의 숫자를 입력해 주세요.")
        return

    selected_domain = menu[choice]
    place_keyword = None
    if selected_domain == AnalysisDomain.TRAVEL_PHOTO and os.getenv("TOUR_API_KEY"):
        place_keyword = input("TourAPI 조회용 관광지명 입력 (예: 경복궁, 없으면 Enter): ").strip() or None

    # 1) 공식 URL 자료 불러오기
    fetched_urls = fetch_domain_urls(selected_domain)

    # 2) 공공 OpenAPI 키가 있으면 추가 실시간 조회
    openapi_text = fetch_optional_openapi_text(selected_domain, keyword=place_keyword)

    # 3) system_instructions 동적 조립
    system_instruction = build_system_instruction(selected_domain, fetched_urls, openapi_text)

    # 4) 이미지 분석 선택 실행 (OPENAI_API_KEY가 있을 때만 호출)
    ai_report: Optional[ImageAnalysisReport] = None
    if os.getenv("OPENAI_API_KEY"):
        img_source = input(
            f"\n[{DOMAIN_LABELS[selected_domain]}] 분석할 이미지 파일 경로 또는 URL (URL 수집 결과만 보려면 Enter): "
        ).strip()
        if img_source:
            print("\nOpenAI Vision 정밀 이미지 분석 중... (잠시 기다려 주세요)")
            ai_report = run_openai_vision_analysis(img_source, selected_domain, system_instruction)
    else:
        print("\n[안내] OPENAI_API_KEY가 미설정되어 URL 자료 수집 및 system_instructions 생성 결과를 우선 출력합니다.")

    # 5) 터미널 출력 + JSON/HTML 저장 + 브라우저 자동 표시
    print_terminal_summary(selected_domain, fetched_urls, system_instruction, ai_report)
    save_and_open_report(selected_domain, fetched_urls, system_instruction, ai_report)


if __name__ == "__main__":
    main()