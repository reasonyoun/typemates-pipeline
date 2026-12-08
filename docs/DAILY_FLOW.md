# 매일 쇼츠 자동 흐름 (업로드 직전까지)

실행 주체: 프로젝트 스레드 'Automate shorts up to upload' (PC 연결 스레드, 매일 11:27 KST 예약으로 깨움).
끝 지점: 검수용 미리보기 mp4가 `/mnt/project-files/daily/<id>/` 와 PC `클로드 브라우저 접속\Typemates\renders\<id>\` 에 있고, 사용자에게 보고된 상태. 업로드·공개는 사용자 승인 뒤에만.

1. 준비: 프로젝트 메모리, 이 저장소 최신(`git pull`), `docs/STYLE.md`, `ff/policy.py`, 최근 `episodes/*/episode.yaml` 확인(겹침 방지).
2. 주제: **'만약에(What if)' 시리즈**(사용자 2026-12-08 09:45 KST). 제목·훅은 "만약 ~라면?" 형태, 예: 7일 동안 초콜릿만 먹으면? / 남극 얼음이 전부 녹으면? 11시 브리핑에서 연결할 이슈가 있으면 훅으로 쓰고, 없으면 자체 '만약에' 아이디어. YPP 반복 판정을 피하려 편마다 전개·계산·결말은 다르게(같은 틀에 소재만 교체 금지). 정치·실존인물 의혹 제외.
3. 대본: 출처 3+, 직접 계산, 미아·레오 상황극. **확정 전 youtube-agent 스킬(yt-script 훅 채점, yt-package 제목/썸네일 검수) 필수.** `python -m ff.policy` 통과.
4. 2D 에셋(Gemini): `episode.yaml`의 `props2d:` 목록(파일명 + Gemini 프롬프트: 종이공예 톤, 투명 배경 느낌, 흰/단색 배경 시트)으로 Aside 내장 브라우저의 Gemini(Pro, 이성윤)에서 생성, Downloads를 거치지 않고 화면에서 직접 가져와 `episodes/<id>/props2d/*.png`로 저장(배경 제거 후 투명 PNG). 사용자 승인 불필요. 한도 차면 초기화 시각 뒤 재시도, 그래도 안 되면 에셋 없이(3D 소품) 렌더하고 보고에 표기.
5. scene.py/blender shot에서 props2d 이미지를 쓴다(그래픽은 3D와 2D 섞기, 자막 스타일 B).
6. main에 push 후 Actions `render-episode`를 workflow_dispatch(`episode=episodes/<id>`, `upload=no`). push만으로는 렌더가 돌지 않는다.
7. 30분 뒤부터 45·60분 간격으로만 확인(`gh api repos/reasonyoun/typemates-pipeline/actions/runs`). 실패하면 로그를 읽고 고쳐 최대 2회 재시도.
8. 받기(PC에 gh 설치·로그인 완료): `pwsh -NoProfile -File "C:\Users\leesu\Desktop\클로드 브라우저 접속\Typemates\tools\get_render.ps1" -RunId <run id> -Artifact final-<run번호> -CleanTemp` → `renders\sNNN\`에 mp4·srt·description.txt. 클라우드로는 device_stage_files → /mnt/project-files/daily/<id>/. (이 PC 명령은 PC 연결 스레드가 Remote Control 세션으로 실행)
9. 검수: ffprobe(길이·해상도·오디오), 컨택트시트 몇 장 확인, 정책 체크리스트. 문제 있으면 고쳐 6으로.
10. 보고: 사용자에게 영상·제목·설명·훅 점수·출처 첨부 + 결재함에 '업로드 승인 요청'(threadUrl 포함). 업로드는 승인 뒤(YT 업로드 Secrets가 생기면 `upload=` 공란으로 비공개 업로드까지).

PC가 꺼져 있으면 4·8을 건너뛰고(에셋 없이 렌더) 아티팩트 위치만 보고한 뒤, PC가 켜지는 날 이어서 받는다.
