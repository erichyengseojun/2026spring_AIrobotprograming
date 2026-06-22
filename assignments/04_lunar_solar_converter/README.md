# 과제 04 — 양력/음력 변환기

## 🎯 과제 개요

ROS2의 **서비스(Service)** 통신을 활용한 양력 ↔ 음력 날짜 변환기.

사용자가 클라이언트로 날짜를 입력 → 서버가 변환 결과를 응답하는
**1:1 동기 요청-응답** 구조를 직접 구현해보는 과제입니다.

## 🏗️ 권장 구조

```
04_lunar_solar_converter/
├── README.md
├── srv/
│   └── ConvertDate.srv       ← 커스텀 서비스 인터페이스
├── converter_server.py       ← 변환 로직을 제공하는 서버 노드
├── converter_client.py       ← 사용자 입력을 받아 요청하는 클라이언트 노드
├── package.xml               ← (ROS2 패키지화한 경우)
└── setup.py                  ← (ROS2 패키지화한 경우)
```

## 📐 서비스 인터페이스 예시 (`ConvertDate.srv`)

```
# 요청
int32 year
int32 month
int32 day
string direction    # "solar_to_lunar" 또는 "lunar_to_solar"
---
# 응답
int32 result_year
int32 result_month
int32 result_day
bool success
string message
```

## 💡 변환 라이브러리

Python에서는 다음 라이브러리 중 하나를 활용:

| 라이브러리 | 설치 | 특징 |
|---|---|---|
| `korean_lunar_calendar` | `pip install korean_lunar_calendar` | 한국 음력 (1391~2050) |
| `lunardate` | `pip install lunardate` | 중국식 음력 |
| `convertdate` | `pip install convertdate` | 다양한 달력 변환 |

> 자료에 명시된 라이브러리가 따로 있다면 그걸 우선 사용하세요.

