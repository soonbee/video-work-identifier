[English](datasets.md) | **한국어**

# 데이터셋

> 이 문서는 영문 문서의 번역입니다. 내용이 다르면 영문 문서를 따르세요.

저장소에는 영상 파일이 없습니다. 아래 도구로 공식 사이트에서 직접 받거나 새로 만듭니다.

## 영상 폴더 만드는 법

영상 하나를 폴더 하나에 넣습니다. 파이프라인은 폴더 이름을 영상 ID로 씁니다.

```
data/raw/<영상-id>/
  source.<mp4|mkv|mov|avi|m4v|webm>
  metadata.yaml
```

`metadata.yaml`에는 다음을 적습니다.

```yaml
id: big_buck_bunny     # 필수. 영상 ID. 판정 결과로 이 값이 나옵니다
title: Big Buck Bunny  # 선택. 결과 보고서에 표시할 이름
tags: [crop]           # 선택. 보고서에서 태그별로 정확도를 따로 계산
```

그 밖의 항목(라이선스, 출처, 시리즈명 등)도 자유롭게 적을 수 있습니다. 적은 내용은 store에 함께 저장되므로, 판정 방법을 직접 만들 때 활용할 수 있습니다.

내 영상을 쓰려면 이 구조대로 폴더를 만들면 됩니다.

## Blender 공개 영화 (`tools/dataset.py download`)

Blender 재단이 Creative Commons Attribution(CC BY) 라이선스로 공개한 영화입니다. 출처만 밝히면 누구나 자유롭게 쓸 수 있습니다. 도구는 `download.blender.org`에서 바로 받으며, 이 저장소가 영상을 다시 배포하지는 않습니다.

| ID | 작품 | 받는 파일 | 크기 | 라이선스 | 기본으로 받음 |
|---|---|---|---|---|---|
| `big_buck_bunny` | Big Buck Bunny (2008) | 320x180 mp4 (zip) | 약 62 MB | CC BY 3.0 | ✅ |
| `elephants_dream` | Elephants Dream (2006) | 480p mov | 약 99 MB | CC BY 2.5 | ✅ |
| `tears_of_steel` | Tears of Steel (2012) | 720p mov | 약 355 MB | CC BY 3.0 | ✅ |
| `sintel` | Sintel (2010) | 720p mkv (zip) | 약 650 MB | CC BY 3.0 | `--films sintel`로 추가 |

```bash
python tools/dataset.py download                    # 기본 3편
python tools/dataset.py download --films sintel     # Sintel 추가
```

### 라이선스와 출처 표기

각 작품 공식 사이트에 적힌 내용입니다(2026-12-02 확인). 내려받으면 `metadata.yaml`에도 `license`, `license_page`, `credit`, `source_url`이 자동으로 기록됩니다.

| 작품 | 출처 표기 문구 | 근거 |
|---|---|---|
| Big Buck Bunny | (c) copyright 2008, Blender Foundation / www.bigbuckbunny.org | [peach.blender.org/about](https://peach.blender.org/about/) |
| Elephants Dream | (c) copyright 2006, Blender Foundation / Netherlands Media Art Institute / www.elephantsdream.org | [orange.blender.org](https://orange.blender.org/blog/creative-commons-license-2/) |
| Tears of Steel | (CC) Blender Foundation \| mango.blender.org | [mango.blender.org/sharing](https://mango.blender.org/sharing/) |
| Sintel | © copyright Blender Foundation \| durian.blender.org | [durian.blender.org/sharing](https://durian.blender.org/sharing/) |

- 영상 전체를 다시 배포하거나 상영할 때는 **엔딩 크레딧 전체**를 포함해야 합니다. 일부 장면만 쓸 때는 위의 출처 문구를 적으면 됩니다.
- **로고와 상표**(Blender 로고, 각 프로젝트 로고, Creative Commons 로고 등)는 자유롭게 쓸 수 없습니다.
- **따로 배포된 음악 파일은 라이선스가 다릅니다.** Elephants Dream의 추가 오디오는 CC BY-NC-ND 2.5, Tears of Steel 사운드트랙은 CC BY-ND 3.0입니다(다운로드 서버의 `copyright.txt`). 이 파이프라인은 화면만 쓰고, 테스트 클립을 만들 때 소리를 뺍니다.

## 가짜 영상 (`tools/dataset.py synthetic`)

ffmpeg에 들어 있는 테스트 화면(`testsrc2`, `mandelbrot`, `life`, `cellauto`)으로 2분짜리 영상 4개를 만듭니다. 내려받을 필요도 없고 저작권 걱정도 없어서, 설치가 잘 되었는지 빠르게 확인하거나 CI에서 돌리기 좋습니다.

```bash
python tools/dataset.py synthetic            # data/raw/synth_*
```

## 테스트 클립 (`tools/dataset.py clips`)

정확도를 잴 때 쓸 짧은 영상을 만듭니다. 원본의 아무 위치에서나 30초를 잘라낸 뒤 아래처럼 변형합니다. 인터넷에 다시 올라온 영상이 화질이 떨어지거나, 잘리거나, 뒤집히는 경우를 흉내 낸 것입니다.

| 변형 | 내용 | 기본으로 만듦 |
|---|---|---|
| `plain` | 다시 압축만 함 | ✅ |
| `lowres` | 세로 180픽셀로 줄임 | ✅ |
| `crop` | 가운데 80%만 남김 | ✅ |
| `letterbox` | 화면을 80%로 줄이고 둘레에 검은 띠를 넣음 | ✅ |
| `mirror` | 좌우를 뒤집음 | `--variants ... mirror`로 추가 |

```bash
python tools/dataset.py clips data/raw/big_buck_bunny data/raw/tears_of_steel data/raw/elephants_dream
python tools/dataset.py clips data/raw/sintel --count 5 --length 20 --variants plain mirror
```

결과는 `data/test/<영상-id>__<변형>__<번호>/`에 저장됩니다. 각 폴더의 `metadata.yaml`에는 원본의 `id`, `title`과 `tags: [<변형>]`이 들어갑니다. 자르는 위치는 `--seed`로 정해지므로, 다시 실행해도 같은 클립이 나옵니다.

**등록하지 않을 영상으로도 클립을 만드세요.** 등록하지 않은 영상의 클립으로 테스트해야, 모르는 영상에 "모름"이라고 제대로 답하는지 알 수 있습니다.
