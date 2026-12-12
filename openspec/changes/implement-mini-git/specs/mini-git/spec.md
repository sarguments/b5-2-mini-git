## Purpose

파일 내용 없이도 하나의 세션에서 브랜치의 분기, 커밋의 부모 관계, 검색·정렬 결과를 직접 관찰하고 재현하게 한다.

## ADDED Requirements

### Requirement: 대화형 명령 처리
The CLI SHALL run on Python 3.10+ with `python main.py`, repeat `mini-git> `, handle case-insensitive commands and quoted strings, and stop on exit, quit or EOF.

#### Scenario: 인용부호와 오류 복구
- **WHEN** `iNiT "김 하나"` 후 따옴표가 닫히지 않은 입력, 인자 수 오류, 허용되지 않은 옵션을 입력한 다음 `COMMIT "새 기록"`을 실행한다.
- **THEN** 각각 `Invalid args`를 출력하고, 오류 없이 김 하나의 새 기록을 하나만 만든다.

#### Scenario: 별도 실행
- **WHEN** 프로세스를 종료한 뒤 새로 시작한다.
- **THEN** 파일이나 네트워크에 이력을 저장하지 않으며 초기화 전 명령으로 기록을 만들 수 없다.

### Requirement: 브랜치와 커밋
The repository SHALL initialize a main branch and author once, branch from the current tip without switching, switch only to known branches, and create unique, hash-addressable, acyclic commits with author, timestamp, message and zero or more existing parents.

#### Scenario: 분기와 HEAD
- **WHEN** main의 첫 커밋 뒤 `BRANCH topic`으로 분기하고 양쪽에서 같은 메시지를 커밋한다.
- **THEN** 두 해시가 다르며 부모는 모두 첫 커밋이다. 각 생성 응답에는 브랜치명과 해시가 있다.

#### Scenario: 잘못된 참조
- **WHEN** 없는 브랜치로 전환하거나 모르는 해시를 조회한다.
- **THEN** 각각 `Unknown branch: <name>` 또는 `Unknown commit: <hash>`를 출력하며 HEAD를 유지한다.

### Requirement: 전체 로그와 정렬
The log SHALL identify every commit by hash, author, timestamp and message, place parents before children by default, and support stable ascending timestamp or author order without standard sorting APIs.

#### Scenario: 시간 역전과 동률
- **WHEN** 자식 시각이 부모보다 앞서거나 서로 같은 시각인 커밋을 포함해 `LOG`와 `LOG --sort-by=date`를 실행한다.
- **THEN** 기본은 모든 분기에서 부모가 먼저이고 날짜순은 이른 시각부터이며 동률은 생성 순서다.

#### Scenario: 작성자 기준
- **WHEN** 작성자가 Zoe, Amy, Zoe 순인 기록에 `LOG --sort-by=author`를 적용한다.
- **THEN** Amy 다음에 Zoe의 두 기록이 원래 순서로 온다.

### Requirement: 무방향 경로와 방향성 조상
The system SHALL use no graph library. PATH SHALL minimize the number of undirected parent-child edges and break ties by the lexicographically least `hash1->hash2->...` string. ANCESTORS SHALL return all and only strict ancestors once each.

#### Scenario: 형제, 자기 자신, 단절
- **WHEN** 형제끼리, 같은 커밋끼리, 빈 브랜치에서 각각 시작한 독립된 루트끼리 경로를 묻는다.
- **THEN** 공통 부모 경유 경로, 정점 하나, `No path`를 각각 출력한다.

#### Scenario: 다중 부모
- **WHEN** 부모가 둘인 커밋에서 두 부모의 공통 부모까지 최단 경로가 두 개이고 사전순이 뒤인 부모가 먼저 등록되었다.
- **THEN** 더 작은 문자열의 경로를 택하며 조상 목록에는 양쪽 부모와 공통 부모가 한 번씩만 나온다.

### Requirement: 역색인 검색
The system SHALL update token and author postings upon commit and fetch candidates from those postings instead of scanning all commits.

#### Scenario: 토큰과 구
- **WHEN** `Add LOGIN login`, `login add`, `logins`를 기록하고 `SEARCH login` 및 `SEARCH "add login"`을 실행한다.
- **THEN** 공백 분리와 소문자 변환 뒤 첫 검색은 앞의 두 커밋을 한 번씩 반환하고 두 번째는 연속된 구가 있는 첫 커밋만 반환한다.

#### Scenario: 작성자
- **WHEN** `SEARCH --author="김 하나"`를 실행한다.
- **THEN** 작성자 이름이 정확히 같은 커밋만 생성 순서대로 반환한다.
