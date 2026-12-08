# YouTube 자동 업로드 설정 (한 번만)

PC 없이 Actions가 영상을 올리려면 구글 동의가 한 번 필요합니다. 비밀값은 저장소에 넣지 말고 GitHub Secrets에만.

1. console.cloud.google.com → 새 프로젝트(예: typemates) → "API 및 서비스" → 라이브러리 → **YouTube Data API v3** 사용.
2. OAuth 동의 화면: 외부 → 앱 이름 아무거나, 테스트 사용자에 채널 소유 구글 계정 추가 → **"앱 게시(프로덕션으로)"** 누르기.
   (테스트 상태로 두면 토큰이 7일마다 만료됩니다. 게시하면 '확인되지 않은 앱' 경고가 뜨지만 본인 계정은 "고급 → 이동"으로 진행 가능.)
3. 사용자 인증 정보 → OAuth 클라이언트 ID 만들기 → 유형 **"TV 및 입력 제한 기기"** → 클라이언트 ID/보안 비밀 복사.
4. **주의: 같은 구글 계정에 Fermi's Fault 채널이 있어요. 채널 선택 화면에서 반드시 Typemates를 고르세요.** 잘못 고르면 영상이 Fermi's Fault로 올라가요.
   `YT_CLIENT_ID=... YT_CLIENT_SECRET=... python tm/ytauth.py` 실행 → 나온 주소에서 코드 입력 → 계정 선택 시 **Typemates 채널** 선택 → 허용 → `YT_REFRESH_TOKEN` 출력.
5. 저장소 Settings → Secrets → Actions 에 `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` 3개 등록.

주의: 심사(audit) 안 받은 API 프로젝트의 업로드는 구글이 **비공개로 잠급니다.** 그래서 비공개로 올리고 Studio에서 공개 전환(승인)하는 흐름입니다. 하루 1편은 할당량(10,000 중 약 1,650) 안에 충분합니다.
썸네일: `episodes/<id>/thumbnail.png`가 있으면 올리고, 채널 전화 인증 전이면 건너뜁니다.

업로드 후 `episodes/<id>/UPLOADED.json`의 영상이 Studio의 Typemates 채널에 있는지 첫 회에 꼭 확인하세요(토큰이 가리키는 채널은 API 권한만으로는 조회되지 않습니다).
