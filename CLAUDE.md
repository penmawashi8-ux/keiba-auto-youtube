# プロジェクトルール

## 会話の言語
- このリポジトリでの作業中は、ユーザーへの返答・途中経過の報告をすべて日本語で行うこと

## ライブラリ制約

### Pillow (PIL) は完全使用禁止
- **新規・既存コードを問わず** `from PIL import ...` / `import PIL` を一切使わないこと
- 過去のコードにPillowが残っていた場合も、触る機会があれば即座にffmpegに置き換えること
- 背景画像・フレーム画像の生成は **ffmpeg の lavfi/geq フィルター、drawtext、またはdrawbox** で行う
- サムネイルは **ffmpegのフレーム抽出**（`ffmpeg -ss 0.5 -i video.mp4 -vframes 1 thumbnail.jpg`）で生成する
- numpy も Pillow と一緒に使われていたため、同様に使用禁止

### ffmpeg で動画処理を行う際の注意
- `drawbox` はGitHub Actions環境で失敗するケースがあるため使用禁止
- テキスト背景パネルは `drawtext` の `box=1:boxcolor=...:boxborderw=N` オプションで実現する
- 日本語テキストは `text=` ではなく `textfile=` を使ってファイル経由で渡す（エスケープ問題を回避）
- ASS字幕の色は `&HAABBGGRR` 形式（ABGRの順）

### TTS (edge-tts) ボイス
- ニュースシリーズ: `ja-JP-KeitaNeural`（男性）
- 名馬列伝シリーズ: `ja-JP-NanamiNeural`（女性）
- `ja-JP-NaokiNeural` は存在しないため使用禁止

### TTS の読み辞書（人名の誤読対策）
- 置換ロジックは `scripts/reading_utils.py` に集約されている（generate_audio.py / quiz_step3_video.py が使用）
- **騎手は `data/jockeys.json`、調教師は `data/trainers.json`** に姓名分割形式で登録する:
  `{"surname": "鮫島", "surname_kana": "さめしま", "given": "克駿", "given_kana": "かつま"}`
- フルネーム・省略表記（鮫島駿）・姓のみ（鮫島）・1文字姓+後続語（武騎手・堀師）は自動展開されるので、バリエーションを手で追加しない
- `data/readings.json` は競馬用語など人名以外の単純置換専用
- 上記ファイルを変更すると `.github/workflows/tts_reading_test.yml` が自動実行され、読み変換チェックとWhisperによる発音確認が走る（結果は `tts-test-output` ブランチ）

## YouTubeサムネイル設定について

このチャンネルは **YouTube Shorts（縦1080×1920）** を投稿している。

### 現在の状況（2026年6月更新）

**公式 `thumbnails().set()` API が Shorts でも有効になった。**
以前は HTTP 200 を返すだけで無視されていたが、YouTube側の仕様変更により
コード変更なしでカスタムサムネイルが反映されるようになった。

**2026年11月: 公式の注意書きで「ショートは動画の処理完了（processingDetails.processingStatus = succeeded）後に
thumbnails().set() を呼ぶこと。処理中に呼ぶと反映されないことがある」と明記された。**
アップロード直後に set すると HTTP 200 でも反映されない。`scripts/yt_thumb.py` の `set_when_ready()` を使う
（処理完了を待ってから設定し、snippet.thumbnails に `shortsAspectRatio`（9:16）が付けば反映済み）。
投稿済みの動画に付け直すときは `data/thumb_set/*.json` → `.github/workflows/thumb_set.yml`。

**重要: サムネイル画像は動画と同じ縦解像度（1080×1920）のまま送ること。**
ffmpegのフレーム抽出時に `-s 1280x720` などで横長にリサイズすると、
潰れた横長画像がそのままShortsのサムネイルとして表示されてしまう（2026年6月に発生・修正済み）。

正しい抽出コマンド:
```
ffmpeg -y -ss 0.5 -i video.mp4 -vframes 1 -q:v 2 thumbnail.jpg
```
（`-s` によるリサイズ指定は禁止。動画ネイティブの縦横比を維持する）

### サムネイルの標準デザイン（2026年12月〜、ユーザー指定「ずっとこの感じで」）

新しく作る動画のサムネイルは、横・ショートとも `scripts/thumb_lux.py` の部品で作る（ffmpeg だけで動く。実例は `scripts/year_thumbs.py`）。
- 主役は1つ。**いちばん大きい文字は数字か結論**で、金のグラデーション＋白い縁＋光（`text(..., Lux.GOLD, glow=...)`）
- 人物は写真から切り抜いて白い縁と光をつけ（`cut`）、背景は放射光（`rays`）。人物を実在の別の場所の写真に合成しない
- 馬やレースは斜めの写真パネル（`panel`）。企画名は赤い札（`plate`、`year_thumbs.py` の `badge`）
- 文字は白・金・赤の3色が基本で、行は3〜4つまで。横動画の右下は再生時間の表示と重なるので空ける
- 写真は自由ライセンス（NC・ND は不可）で撮影者が分かるものだけ使い、概要欄にクレジットを書く
- フォントは Dela Gothic One（OFL）: `npm pack @expo-google-fonts/dela-gothic-one` の中の ttf。リポジトリには入れない
- タイトルやサムネイルが「？」で終わるときは、答えを必ず動画の中に入れる
- 投稿済みの動画への差し替え・タイトル変更は `data/thumb_set/<名前>.json`（`video` / `thumbnail` / `title`）

### 動画の画面の明るさ（2026年12月30日、ユーザー指摘「全体的に暗い」）

- 写真は暗くしない。文字は濃紺のふちどりで読ませ、下敷きは黒でなく薄い紺のグラデーションにする（`scripts/cine.py` の `DIM` / `SHADE`）
- 周辺減光・黒い背景・灰色の文字は使わない。文字は白・金が基本
- ショートの文字は幅850pxまで（右端は高評価などのボタンが重なる）

### 過去の調査記録（参考）

API が無効だった時代に試して全滅した方法:

| 方法 | 当時の結果 |
|---|---|
| 公式 `thumbnails().set()` API | HTTP 200 を返すが無反応（現在は有効） |
| YouTube Studio 内部API `youtubei/v1/video_manager/metadata_update` | HTTP 500 backendError（SAPISIDクッキーが必要と推測） |
| Playwright + ブラウザ自動操作 | GitHub Actions ではクッキーのセッションが維持できず断念 |

内部API・Playwright への再挑戦は不要。公式APIで足りる。
