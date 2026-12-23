# PRoll 기술 스택과 검증 환경

제품은 설계 초안 0.2 단계입니다. 아직 제품 빌드 설정과 플랫폼별 실행 결과가 없습니다.

## 개발 환경

- Rust 코어가 확률 계산, 규칙 실행과 재생 대조를 맡습니다.
- Unity C# 계층이 입력 검증, 버퍼 재사용과 리소스 수명을 관리합니다.
- plan-0001에서 Unity 6.x 패치, Rust 도구 체인, SDK, 백엔드와 실제 기기를 기록합니다. 제품 의존성과 버전은 미정입니다.
- Windows x64, Android ARM64, iOS ARM64를 우선 검증합니다. WebGL 지원 범위는 연동 실험 후 결정합니다.

## 프로젝트 검증

문서 관리 도구는 Python 3.10 이상과 표준 라이브러리를 사용합니다. 프로젝트 루트에서 실행합니다.

```bash
python scripts/doc-manager.py validate
python tests/test_docs.py
```

첫 명령은 문서 식별자, 상태, 발급 기록과 목록을 검사합니다. 두 번째 명령은 임시 공간에서 CLI 동작을 검증합니다. 상대 링크와 본문은 별도로 확인합니다.

제품 빌드, 테스트, 정적 분석과 포맷 검사 명령은 미정입니다. 실제 환경에서 확인한 명령과 실행 결과를 해당 작업 문서에 남깁니다.

## 관련 문서

[범위와 구조](spec-0001@scope.md) · [Unity 연동과 성능](spec-0004@unity.md) · [인수 테스트](spec-0005@acceptance.md) · [문서 관리 CLI](../ai-rules/doc-gen-cli-rule.md)
