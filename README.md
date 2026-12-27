# Poly P3200 ChatGPT Dictation

Poly Calisto 3200의 통화 버튼과 음소거 버튼으로 Windows용 ChatGPT 데스크톱 앱의 받아쓰기를 제어하는 도우미입니다. 이 프로젝트는 HP Poly 또는 OpenAI와 제휴하지 않습니다.

## 준비

- Windows 11 x64와 ChatGPT Windows 데스크톱 앱이 필요합니다. 현재 지원하는 앱 패키지는 `OpenAI.Codex_2p2nqsd0c76g0`입니다.
- Poly Calisto 3200 USB 스피커폰이 필요합니다. 실장치에서 확인한 USB ID는 `VID_047F&PID_014C`입니다.
- Windows의 **설정 → 시스템 → 소리 → 입력**에서 Calisto 3200을 마이크로 선택하고, ChatGPT 입력창에서 `Ctrl+Shift+D`가 받아쓰기를 제어하는지 확인합니다.

## 설치

1. [최신 릴리스](https://github.com/activegptuser/poly-p3200-chatgpt-dictation/releases/latest)에서 `*-windows-x64-setup.exe`를 받습니다.
2. EXE를 실행하고 설치를 완료합니다. Python은 설치 파일에 포함되어 있습니다.
3. 기존 아이콘으로 ChatGPT를 엽니다.

설치 프로그램은 현재 사용자의 `%LOCALAPPDATA%\PolyP3200`에 도우미를 설치하고, 사용자 시작 프로그램 폴더에 `Poly P3200 ChatGPT.lnk`를 등록합니다. 관리자 권한은 필요하지 않습니다. 이전에 소스 설치 스크립트를 사용했다면 기본 설치 폴더와 바로가기를 이어서 사용합니다.

이후 Windows 로그인 시 확인 프로그램이 백그라운드에서 대기합니다. 기존 ChatGPT 아이콘으로 앱을 열고 P3200을 연결하면 도우미가 준비됩니다.

## 사용

| 버튼 동작 | ChatGPT 받아쓰기 |
| --- | --- |
| 통화 LED 켜기 | 시작 |
| 음소거 켜기 | 진행 중인 구간을 마쳐 텍스트로 변환 |
| 음소거 끄기 | 음소거로 멈춘 경우 같은 ChatGPT 창에서 다음 구간 시작 |
| 통화 LED 끄기 | 종료. 음소거로 멈췄다면 재개 취소 |

ChatGPT 입력창을 활성화한 상태에서 조작합니다. 음소거 상태는 도우미가 실행될 때 꺼짐으로 초기화되고 이후 버튼을 누를 때마다 반전됩니다. 도우미가 시작될 때 기기 음소거 표시도 꺼져 있어야 두 상태가 맞습니다. 음소거 해제는 앞 구간의 텍스트가 표시된 다음에 하면 됩니다.

도우미는 P3200의 USB 버튼 보고서를 읽고 활성 ChatGPT 창에 `Ctrl+Shift+D`를 전송합니다. 마이크 오디오 처리는 ChatGPT 앱이 담당합니다. `%LOCALAPPDATA%\PolyP3200\dictation.log`에는 버튼 처리와 단축키 전송 결과가 기록됩니다. 파형이나 받아쓴 텍스트는 로그에 기록되지 않습니다.

## 제거

Windows **설정 → 앱 → 설치된 앱**에서 **Poly P3200 ChatGPT Dictation**을 제거합니다. 이 작업은 도우미를 종료하고 자동 시작 바로가기를 정리합니다. 로그는 `%LOCALAPPDATA%\PolyP3200`에 남습니다.

## 개발과 라이선스

```powershell
python -E -S -B -m unittest discover -s . -v
```

Windows용 설치 EXE를 빌드하려면 [Inno Setup 6](https://jrsoftware.org/isdl.php)을 설치하고 `./Build-Installer.ps1`을 실행합니다. 빌드 스크립트는 [Python 3.14.11 Windows x64 임베디드 런타임](https://www.python.org/downloads/release/python-31411/)을 공식 사이트에서 받아 SHA-256을 검증한 뒤 패키지에 포함합니다.

Python 3.11 이상이 설치된 PC에서 소스로 실행하려면 `./Install-P3200.ps1`을 사용합니다. 이 방식으로 설치했다면 `./Install-P3200.ps1 -Remove`로 자동 시작을 해제합니다.

이 프로젝트의 소스는 [MIT 라이선스](LICENSE)로 배포합니다. 포함된 CPython 런타임의 라이선스와 고지는 설치 폴더의 `runtime/LICENSE.txt`에 있습니다.
