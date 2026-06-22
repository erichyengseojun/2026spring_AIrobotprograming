# 과제 02 — QoS 조사 및 실습

## 🎯 과제 개요

ROS2의 통신은 **DDS** 기반이며, DDS는 **QoS (Quality of Service)** 정책을 통해
"어떻게 메시지를 주고받을지" 세밀하게 제어할 수 있습니다.

이 과제에서는 QoS의 주요 정책을 조사하고,
서로 다른 QoS 설정으로 퍼블리셔/서브스크라이버를 만들어 동작 차이를 확인합니다.

## 📐 주요 QoS 정책 (참고)

| 정책 | 옵션 | 의미 |
|---|---|---|
| **Reliability** | `RELIABLE` / `BEST_EFFORT` | 메시지 전달 보장 여부 (TCP vs UDP 느낌) |
| **Durability** | `VOLATILE` / `TRANSIENT_LOCAL` | 늦게 구독한 노드에게 과거 메시지를 줄지 |
| **History** | `KEEP_LAST(N)` / `KEEP_ALL` | 큐에 몇 개까지 보관할지 |
| **Depth** | 정수 | KEEP_LAST일 때의 큐 크기 |
| **Deadline** | 시간 | 메시지가 도착해야 하는 최대 주기 |
| **Lifespan** | 시간 | 메시지의 유효 기간 |
| **Liveliness** | `AUTOMATIC` / `MANUAL_BY_TOPIC` | 노드 생존 확인 방식 |

## 🧪 호환성 규칙 (★ 중요)

퍼블리셔와 서브스크라이버의 QoS가 **호환되어야** 통신이 성립합니다.

| Pub \ Sub | RELIABLE | BEST_EFFORT |
|---|---|---|
| **RELIABLE** | ✅ 통신됨 | ✅ 통신됨 |
| **BEST_EFFORT** | ❌ 통신 안 됨 | ✅ 통신됨 |

> 일반 원칙: 서브스크라이버가 더 엄격한 요구를 하면 통신 불가.
