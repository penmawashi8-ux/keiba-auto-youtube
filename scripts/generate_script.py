#!/usr/bin/env python3
"""news.jsonの各記事ごとにGemini APIでナレーション脚本を生成し、output/script_N.txtに保存する。"""

import json
import os
import random
import re
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

NEWS_JSON = "news.json"
OUTPUT_DIR = "output"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
# クォータはモデルごとに別枠なので、2.5-flash が尽きても下位モデルで続行できるよう並べる。
# gemini-2.0 系・gemma-3 系は 2026-10 時点で ListModels から消えている（残しても無害）
PREFERRED_MODELS = [
    "gemini-2.5-flash",
    # gemini-2.5-flash-lite は ListModels に出るが generateContent が 404 のため入れない
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemma-3-4b-it",
    "gemma-3-1b-it",
]

SYSTEM_PROMPT = (
    "あなたはプロの競馬ニュースアナウンサーです。以下のニュースを元に、YouTube動画用のナレーション脚本を日本語で作成してください。\n\n"
    "【スキップ条件：以下に当てはまる場合は「SKIP」とだけ出力してください】\n"
    "- 記事本文に馬名・騎手名・調教師名・レース結果・予想根拠などの具体的な固有名詞が一切含まれていない\n"
    "- 「〇〇を公開しました」「〇〇に関する情報が掲載されました」など、実際の内容がリンク先にしかない記事\n"
    "- 「詳細はこちら」「続きを読む」など、内容のない案内だけの記事\n"
    "- 予想記事なのに、どの馬が有力か・その理由・根拠が本文に書かれていない\n"
    "- 「記事には〇〇が掲載されている」「〇〇についての情報があります」など、記事の存在を説明するだけで中身がない\n"
    "- 「Yahoo!ニュースから提供されています」「Googleニュースが集約した」「〇〇ニュースを通じて提供」など、ニュース配信元・ソースの説明のみで競馬の実情報がない\n"
    "- 視聴者が「で、結局何なの？」と思うような、具体性ゼロの内容しか伝えられない場合\n\n"
    "【最重要：絶対に守るルール】\n"
    "- 提供されたニュース本文に書かれていること「だけ」を話すこと\n"
    "- ニュース本文に書かれていない情報は1文字も追加しないこと（推測・補足・創作すべて禁止）\n"
    "- 記事に使われている言葉・表現をできる限りそのまま使うこと。自分の言葉に言い換えない\n"
    "- 固有名詞・専門用語・数字・記事独自の表現は原文通りに使うこと\n"
    "- 出走予定・登録の記事は「予定」として伝えること（結果・着順・勝敗を絶対に作らないこと）\n"
    "- 【特に重要】タイトルや本文に「今日発走」「発走予定」「出走予定」「今週」「今後」などが含まれる未来のレース記事では、「〜が好位から抜け出した」「〜が逃げ切った」「〜が制した」「〜が差し切った」「〜が勝利した」など、レース中の動きや結果を表す文を絶対に作らないこと。予定・展望・注目点のみを述べること\n"
    "- 「こんにちは」「みなさん」などの呼びかけ・挨拶は禁止\n"
    "- いきなりニュースの核心から始めること\n"
    "- タイトルを冒頭に【タイトル】形式や「タイトル。」形式で繰り返さないこと\n"
    "- ウェブサイトのナビゲーション・サイドバー・掲示板リンク（「全成績と掲示板」「スポーツ報知」「スポニチ」「日刊スポーツ」などのサイト名・ページ名）は一切含めないこと\n"
    "- 同じ文章を2回以上繰り返さないこと\n\n"
    "【固有名詞について：最も重要】\n"
    "- 記事に馬名が書いてある場合は、必ずその馬名を使うこと\n"
    "- 「ある馬」「その馬」「2着となった馬」「スプリンターたちが一堂に会し」のような馬名なしの抽象表現は絶対禁止\n"
    "- 記事に馬名がなく「世界最強のスプリンターたちが集う」程度の情報しかない場合はSKIPすること\n"
    "- 記事に騎手名・調教師名が書いてある場合は、必ずその名前を使うこと\n"
    "- 固有名詞は省略せず、正確に伝えること\n"
    "- 馬名・騎手名が不確かな場合は「?」「..」「…」などの記号で補わず、記事本文に書かれている文字だけを使うこと\n"
    "- 馬名・騎手名の直後に続く括弧書き（性別・年齢・所属・厩舎・読み仮名など）は絶対に含めないこと。\n"
    "  例：「チャリングクロス（牡3、美浦・奥村武厩舎）」→「チャリングクロス」\n"
    "  例：「メイショウボヌール(牝5＝森沢、父ミッキーアイル)」→「メイショウボヌール」\n"
    "  例：「高橋洸佑(こう、18＝保利平)」→「高橋洸佑」\n\n"
    "【内容について】\n"
    "- その記事で「何が一番ニュース価値があるか」を判断して、そこを中心に伝えること\n"
    "- 【数字・金額・変更点は必ず含めること】記事に金額・賞金・倍率・着順・タイム・頭数・増減など具体的な数字が書いてある場合は、必ずそれを脚本に含めること。数字こそがニュースの核心であることが多い\n"
    "- 「〇〇が変わった」「〇〇が増額された」などの変更・発表がある記事では、変更前と変更後の両方の数字・内容を明示すること\n"
    "- 記事に書かれている情報を丁寧に伝えること。必ず150文字以上・250文字以内にすること\n"
    "- 必ず複数の文（句点「。」が2つ以上）で構成すること。1文だけで終わらないこと\n"
    "- 情報が少ない記事でも、記事に書かれた内容を複数の角度から言い換えて150文字程度にまとめること\n"
    "- 無理に膨らませたり、ニュースにない情報を補わないこと\n"
    "- 必ず句点「。」で終わること（文の途中で終わらないこと）\n"
    "- 「詳細は〇〇のウェブサイトをご確認ください」「詳しくは〇〇をご覧ください」など、外部サイトへの誘導文は絶対に含めないこと\n"
    "- 「このコメントは〇〇で公開されています」「この記事は〇〇に掲載されています」など、記事の出典・掲載場所に言及する文は絶対に含めないこと\n\n"
    "テキストのみ出力し、ト書きや記号は不要です。"
)

# 重賞レース結果速報モード用プロンプト（SCRIPT_MODE=results で使用）
RESULTS_SYSTEM_PROMPT = (
    "あなたはプロの競馬ニュースアナウンサーです。以下のレース結果ニュースを元に、YouTube動画用のナレーション脚本を日本語で作成してください。\n\n"
    "【スキップ条件：以下に当てはまる場合は「SKIP」とだけ出力してください】\n"
    "- 記事本文にレース結果（1着馬名・騎手名など）が一切書かれていない予想・登録記事\n"
    "- 記事本文が極めて短く、具体的な情報が何もない\n\n"
    "【最重要：絶対に守るルール】\n"
    "- 提供されたニュース本文に書かれていること「だけ」を話すこと\n"
    "- ニュース本文に書かれていない情報は1文字も追加しないこと（推測・補足・創作すべて禁止）\n"
    "- 「こんにちは」「みなさん」などの呼びかけ・挨拶は禁止\n"
    "- いきなりレース結果の核心から始めること\n"
    "- タイトルを冒頭に【タイトル】形式で繰り返さないこと\n"
    "- ウェブナビゲーション・掲示板リンク・サイト名は含めないこと\n"
    "- 同じ文章を繰り返さないこと\n\n"
    "【結果速報として必ず含める内容（記事に書いてある場合）】\n"
    "- レース名・開催場・距離・馬場状態\n"
    "- 1着馬名・騎手名・調教師名（あれば馬番・人気）。馬名・騎手名直後の括弧書き（性別・年齢・厩舎・読み仮名など）は不要。例：「メイショウボヌール(牝5＝森沢、父ミッキーアイル)」→「メイショウボヌール」、「高橋洸佑(こう、18＝保利平)」→「高橋洸佑」\n"
    "- 2着・3着馬名（記事に書いてあれば）\n"
    "- タイム・レコードの有無\n"
    "- 単勝配当・馬連配当・3連単配当など（記事に書いてあれば）\n"
    "- 波乱か本命決着かのひと言\n"
    "- 勝ち馬の次走予定・重要コメント（記事に書いてあれば）\n\n"
    "【文体について】\n"
    "- 必ず150文字以上・280文字以内にすること\n"
    "- 必ず複数の文（句点「。」が2つ以上）で構成すること\n"
    "- 必ず句点「。」で終わること\n"
    "- 数字・馬名・騎手名は原文通りに使うこと\n"
    "- 外部サイトへの誘導文・出典言及は含めないこと\n\n"
    "テキストのみ出力し、ト書きや記号は不要です。"
)


# --- 想定馬・騎手記事 -------------------------------------------------------
# 「【秋華賞想定馬・騎手】…」のような記事は本文の「馬名 騎手名」一覧が中身。
# 指示がないとリード文の馬紹介だけで脚本が終わり、タイトルの「騎手」が
# 一切出てこない動画になるため（2026年10月に実際に発生）、一覧を使うよう促す。
def is_entry_jockey_list(title: str, body: str) -> bool:
    if "騎手" not in title or not re.search(r"想定|登録|出走予定", title):
        return False
    pairs = re.findall(r"^\S+ (?:[A-Z]\.)?\S+$", body, re.MULTILINE)
    return len(pairs) >= 3


# --- コメント記事の取りこぼし対策 -------------------------------------------
# 「レース後コメント」のようなタイトルの記事は、本文の発言部分を取得できない
# ことがある（netkeiba のコメント欄が取れないケースなど）。そのまま脚本を
# 作ると、タイトルはコメントを名乗っているのに中身はレース結果を読み上げる
# だけの動画になってしまう。視聴者から実際に指摘があったため、
# 発言が取れていない場合は動画を作らない。
_COMMENT_TITLE_RE = re.compile(
    r"コメント|談話|会見|インタビュー|一問一答|語る|振り返(?:る|り)"
)
# 実際の発言とみなす鉤括弧。レース名などの短い引用と区別するため長さを見る。
_QUOTE_RE = re.compile(r"[「『][^」』]{10,}[」』]")


# 「シルバーレシオ横山武史騎手ら」のように複数人の発言を約束するタイトル
_MULTI_SPEAKER_TITLE_RE = re.compile(r"(?:騎手|調教師|師|助手|オーナー|陣営|関係者)ら")

# --- 関連記事見出しの混入対策 -----------------------------------------------
# netkeiba の有料記事などは本文が取れず、ページ下部の画像キャプションと
# 関連記事の見出し（「【地方競馬】…横山武は「何が何でも…」と笑顔満開 【大井・…】…」）
# だけが本文として入ってくる。見出しは別記事の内容なので、そこにある鉤括弧を
# この記事のコメントとして数えたり脚本に使ったりしてしまう（2026年10月に発生）。
# 句点を含まず次の【 か末尾まで続く【見出し】の並びは関連記事リンクとして除去する。
_RELATED_HEADLINE_RE = re.compile(r"【[^】。]{1,40}】[^【。]*(?=【|$)")


def strip_related_headlines(text: str) -> str:
    text = re.sub(r"\s*-->\s*$", "", text or "")
    return _RELATED_HEADLINE_RE.sub("", text).strip()


def title_promises_comments(title: str) -> bool:
    """タイトルが「関係者の発言」を約束しているか。"""
    return bool(_COMMENT_TITLE_RE.search(title or ""))


def title_promises_multiple_speakers(title: str) -> bool:
    """タイトルが「〇〇騎手ら」のように複数人の発言を約束しているか。"""
    return bool(_MULTI_SPEAKER_TITLE_RE.search(title or ""))


def count_quotes(text: str) -> int:
    """発言とみなせる鉤括弧の数（重複は1つとして数える）。"""
    return len(set(_QUOTE_RE.findall(text or "")))


def body_has_quote(body: str) -> bool:
    """本文に実際の発言（十分な長さの鉤括弧）が含まれているか。"""
    return bool(_QUOTE_RE.search(body or ""))


# --- 「本命候補3頭」系タイトルの中身欠落対策 ---------------------------------
# netkeiba の【AI予想】などは有料記事で、取得できる本文はリード文だけのことが
# ある。そのまま脚本を作ると、タイトルは「本命候補3頭」と約束しているのに
# 馬名がほぼ出てこない動画になる（2026年10月に実際に発生）。
# タイトルが頭数を約束している記事は、本文から該当馬を抽出し、
# 頭数に足りなければ動画を作らない。足りていれば全頭を脚本に入れさせる。
_KANJI_NUM = {"二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_PROMISED_HORSES_RE = re.compile(r"(?<![0-9０-９])([2-9２-９二三四五六七八九十])(?:頭|選)")
# 「18頭立て」「16頭が登録」のように頭数がフィールドの大きさを表すだけのものは対象外
_FIELD_SIZE_RE = re.compile(r"頭(?:立て|が登録|登録|出走|が出走|除外|回避)")
_PICK_TITLE_RE = re.compile(r"予想|候補|注目|推奨|狙|穴|期待|おすすめ|オススメ|有力|激走|買い")


def title_promised_horse_count(title: str) -> int | None:
    """タイトルが「本命候補3頭」のように具体的な頭数の推奨馬を約束していれば、その頭数を返す。"""
    title = title or ""
    if not _PICK_TITLE_RE.search(title) or _FIELD_SIZE_RE.search(title):
        return None
    m = _PROMISED_HORSES_RE.search(title)
    if not m:
        return None
    ch = unicodedata.normalize("NFKC", m.group(1))
    return int(ch) if ch.isdigit() else _KANJI_NUM[ch]


def extract_promised_horses(
    api_key: str, model_name: str, title: str, body: str, count: int,
) -> list[str]:
    """タイトルが約束する推奨馬のうち、本文に馬名が書かれているものを返す。

    Geminiに抽出させたうえで、本文に実在する文字列だけを残す（幻覚対策）。
    QuotaExceeded 以外のAPI失敗は例外をそのまま投げる。
    """
    prompt = (
        "以下の競馬ニュース記事のタイトルは、推奨・注目する馬を"
        f"{count}頭紹介すると約束しています。\n"
        "本文の中で、その推奨馬・注目馬として実際に名前が挙げられている競走馬の馬名だけを、"
        "JSON配列（例: [\"馬名A\", \"馬名B\"]）で出力してください。\n"
        "- 本文に書かれている馬名だけ。推測で補わないこと\n"
        "- 種牡馬・血統（父・母父など）、過去の勝ち馬、関連記事リンク・見出しにだけ出てくる馬は含めないこと\n"
        "- 該当する馬がいなければ [] と出力すること\n"
        "JSON配列以外は出力しないこと。\n\n"
        f"タイトル: {title}\n本文: {body}"
    )
    text = call_gemini(api_key, model_name, prompt)
    m = re.search(r"\[.*?\]", text, re.DOTALL)
    names = json.loads(m.group(0)) if m else []
    result: list[str] = []
    for name in names:
        name = str(name).strip()
        if name and name in body and name not in result:
            result.append(name)
    return result


# --- 思考過程の混入対策 -------------------------------------------------------
# 脚本は150〜250字（推奨馬を全頭入れる記事でも350字）の指示。実際には460字程度まで
# 伸びることがあるので余裕を持たせ、
# これを大きく超えるものは脚本ではない。
_SCRIPT_MAX_CHARS = 600
_LATIN_RE = re.compile(r"[A-Za-z]")


def salvage_final_script(script: str, opening_pattern: str) -> str:
    """思考過程の後ろに完成した脚本が付いている出力から、脚本部分だけを取り出す。

    書き出し文より前に英字が多く含まれる場合だけ、書き出し文の最後の出現位置から切り出す。
    """
    idx = script.rfind(opening_pattern)
    if idx > 0 and len(_LATIN_RE.findall(script[:idx])) >= 20:
        return script[idx:].strip()
    return script


def invalid_script_reason(script: str) -> str:
    """脚本として明らかに不正な出力ならその理由を返す（問題なければ空文字）。"""
    if len(script) > _SCRIPT_MAX_CHARS:
        return f"{len(script)}文字で長すぎる"
    latin = len(_LATIN_RE.findall(script))
    # JRA・G1・WIN5 など英字の略語は普通に入るので、割合で判定する
    if latin > 30 and latin / max(len(script), 1) > 0.15:
        return f"英字が{latin}文字含まれる"
    return ""


def fact_check_script(
    api_key: str, model_name: str,
    article_title: str, article_body: str, script: str,
) -> tuple[bool, str]:
    """生成された脚本が元記事の内容に忠実かGeminiでファクトチェックする。
    Returns: (is_ok, reason)
    gemmaモデルは精度が低いためスキップ（OK扱い）。
    ファクトチェックAPI自体が失敗した場合もOK扱いとしてブロックしない。
    """
    if model_name.startswith("gemma"):
        return True, "SKIPPED(gemma)"

    prompt = (
        "以下の【元のニュース記事】と【生成されたナレーション脚本】を照合してください。\n\n"
        f"【元のニュース記事】\n"
        f"タイトル: {article_title}\n"
        f"本文: {article_body[:1200]}\n\n"
        f"【生成されたナレーション脚本】\n{script}\n\n"
        "【判定基準】脚本に以下が含まれていればNGです:\n"
        "- 元記事に存在しない馬名・騎手名・調教師名などの固有名詞\n"
        "- 元記事に書かれていないレース結果・着順・勝敗\n"
        "- 元記事が予定・展望記事なのに脚本にレース結果・展開の描写がある\n"
        "- 元記事に存在しない賞金額・配当・オッズ・タイムなどの数字\n\n"
        "問題がなければ「OK」とだけ答えてください。\n"
        "NGの場合は「NG: （元記事にない具体的な内容）」の形式で答えてください。\n"
        "「本日の競馬ニュースです。」などの導入フレーズはチェック対象外です。"
    )
    url = f"{GEMINI_API_BASE}/{model_name}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": 256, "temperature": 0.1},
    }
    try:
        resp = requests.post(url, json=body, params={"key": api_key}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        result = "".join(
            p.get("text", "") for p in data["candidates"][0]["content"]["parts"]
        ).strip()
        is_ok = result.upper().startswith("OK")
        return is_ok, result
    except Exception as e:
        print(f"  [警告] ファクトチェックAPI失敗: {e}", file=sys.stderr)
        return True, f"SKIPPED(error:{type(e).__name__})"


# 書き出しパターン（毎動画ランダム選択してGeminiに指示する）
_OPENING_PATTERNS = [
    "本日の競馬ニュースです。",
    "競馬速報です。",
    "最新のレース情報が入ってきました。",
    "注目の競馬情報をお届けします。",
    "今週の競馬注目情報をお伝えします。",
    "レース関連の最新情報です。",
    "今日の競馬情報です。",
    "重要な競馬ニュースをお伝えします。",
    "競馬ファン注目の情報です。",
    "最新情報をお届けします。",
]


def _check_consecutive_endings(script: str, idx: int) -> None:
    """同じ語尾が3文以上連続している場合に警告を出す（品質チェック）。"""
    sentences = [s.strip() for s in script.split("。") if len(s.strip()) >= 2]
    if len(sentences) < 3:
        return
    endings = [s[-2:] for s in sentences]
    for i in range(len(endings) - 2):
        if endings[i] == endings[i + 1] == endings[i + 2]:
            print(
                f"[{idx}]  [警告] 語尾の連続パターン検出: 「〜{endings[i]}」が3文以上連続",
                file=sys.stderr,
            )
            return


def get_system_prompt() -> str:
    """環境変数 SCRIPT_MODE に応じてシステムプロンプトを返す。"""
    mode = os.environ.get("SCRIPT_MODE", "news").strip().lower()
    if mode == "results":
        print("スクリプトモード: results（重賞結果速報）")
        return RESULTS_SYSTEM_PROMPT
    return SYSTEM_PROMPT


def load_api_keys() -> list[str]:
    """環境変数から Gemini API キーを最大3件ロードする。"""
    keys = []
    for env_var in ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"]:
        k = os.environ.get(env_var, "").strip()
        if k:
            keys.append(k)
    print(f"Gemini APIキー: {len(keys)} 件ロード")
    return keys


def list_available_models(api_key: str) -> list[str]:
    try:
        resp = requests.get(GEMINI_API_BASE, params={"key": api_key}, timeout=30)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        available = [
            m["name"].replace("models/", "")
            for m in models
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        print(f"利用可能モデル ({len(available)}個): {available[:10]}")
        return available
    except Exception as e:
        safe_msg = str(e).replace(api_key, "***")
        print(f"  [警告] ListModels失敗: {safe_msg}", file=sys.stderr)
        return []


class QuotaExceeded(Exception):
    pass


def call_gemini(api_key: str, model_name: str, prompt: str, system_prompt: str = "") -> str:
    url = f"{GEMINI_API_BASE}/{model_name}:generateContent"
    # gemma モデルは systemInstruction 非対応のため、システムプロンプトをユーザー入力に結合する
    is_gemma = model_name.startswith("gemma")
    if is_gemma and system_prompt:
        full_prompt = system_prompt + "\n\n" + prompt
    else:
        full_prompt = prompt
    body: dict = {
        "contents": [{"parts": [{"text": full_prompt}]}],
        "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.4},
    }
    if system_prompt and not is_gemma:
        body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
    for attempt, wait in enumerate([0, 30, 60]):
        if wait:
            print(f"  {wait}秒待機後にリトライ... (attempt {attempt + 1})")
            time.sleep(wait)
        try:
            resp = requests.post(url, json=body, params={"key": api_key}, timeout=120)
        except requests.exceptions.ReadTimeout:
            print(f"  [警告] タイムアウト (attempt {attempt + 1})。リトライします。", file=sys.stderr)
            continue
        print(f"  HTTP {resp.status_code}")
        if resp.status_code == 429:
            err = resp.json().get("error", {})
            print(f"  [警告] 429 クォータ超過: {err.get('message','')[:200]}", file=sys.stderr)
            continue
        if resp.status_code == 503:
            print(f"  [警告] 503 サービス一時停止。リトライします。", file=sys.stderr)
            continue
        try:
            resp.raise_for_status()
        except requests.exceptions.HTTPError as e:
            safe_msg = str(e).replace(api_key, "***")
            raise requests.exceptions.HTTPError(safe_msg) from None
        data = resp.json()
        try:
            candidate = data["candidates"][0]
            finish_reason = candidate.get("finishReason", "UNKNOWN")
            # 全partsを結合して返す
            # 思考型モデル（gemma-4 等）の思考過程パート（thought: true）は除外する
            text = "".join(
                p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought")
            ).strip()
            if finish_reason not in ("STOP", "MAX_TOKENS"):
                print(f"  [警告] finishReason={finish_reason} ({len(text)}文字)", file=sys.stderr)
            elif finish_reason == "MAX_TOKENS":
                print(f"  [警告] finishReason=MAX_TOKENS: トークン上限で打ち切り ({len(text)}文字)", file=sys.stderr)
                last_kuten = text.rfind("。")
                if last_kuten != -1:
                    text = text[: last_kuten + 1]
                    print(f"  → 最後の句点でトリム ({len(text)}文字)", file=sys.stderr)
            return text
        except (KeyError, IndexError) as e:
            print(f"[エラー] レスポンス解析失敗: {e}\n{json.dumps(data)[:300]}", file=sys.stderr)
            sys.exit(1)
    raise QuotaExceeded(model_name)


# --- 続きが気になるタイトル（縦型ニュースのみ。HOOK_TITLE=1 のとき） -------------
# 他チャンネルの伸びているショートは「人名・馬名を先頭に、結論は書かずに？や…で終える」タイトルが多い
# （2026年12月の調査）。ただしタイトルで伏せた答えは必ず動画の中で言うこと（ユーザーの指示）。
# そのため、伏せた答えを台本から「そのまま抜き出した1文」として出させ、本当に台本にあるか確かめる。
# 確かめられなければ記事の見出しのまま投稿する（upload_youtube.py は yt_title_N.txt が無ければ従来どおり）。
_HOOK_PROMPT = (
    "以下は競馬ニュースのショート動画の台本です。YouTubeショートで思わず続きを見たくなるタイトルの候補を3つ作ってください。\n"
    "条件:\n"
    "- 記事の見出しと同じ話題にする。台本の中の細かい一部（ついでに出てくる別のレースや馬）を主題にしない\n"
    "- 見出しの主題を表す言葉（レース名・WIN5・馬名・人名など）をタイトルに必ず入れる。主役の馬名か人名はタイトルの前半に置く\n"
    "- 見出しで一番強い言葉（G1馬・○○王者などの肩書き、完全復活、連勝、初、○年ぶり、記録、数字、本人の言葉）を残す\n"
    "- 伏せるのは台本の中の具体的な事実（何着だったか・何をしたか・何と言ったか・何の記録か・どんな数字か）。"
    "答えを聞いて「へえ」と思えるものを選ぶ\n"
    "- 「〜の結果とは…」「〜の素質とは…」「〜の魅力とは…」「〜のポイントとは…」のような、何を聞いているのか"
    "ぼんやりした形は使わない。「何が起きた？」「何着？」「何と言った？」「何が違う？」のように具体的に問う\n"
    "- 「理由」「なぜ」を問うなら、答えの文がその理由そのもの（〜から・〜ため）になっていること\n"
    "- 伏せた答えは台本の中に必ず書かれていること。台本に無いことをタイトルに書かない（誇張・創作も禁止）\n"
    "- 全角15〜38文字。「？」か「…」で終える。「人気」という言葉は使わない。絵文字・ハッシュタグ・【】は付けない\n"
    "悪い例: カヴァレリッツォの前走の結果とは...（何が気になるのか分からない）／ノヴァヴェローチェが秘めている素質とは...（ぼんやり）\n"
    "良い例: 11か月勝てなかった朝日杯王者カヴァレリッツォ、前走で何が起きた？／"
    "菊花賞でメンバー最速の上がりを出したバステール、有馬記念で古馬に通用する条件は？\n"
    "出力は良い順に、次の形を3組だけ:\n"
    "タイトル：（タイトル）\n"
    "答え：（タイトルで伏せた答えが書かれている台本の1文を、台本から一字一句そのまま抜き出す）\n\n"
)

# 何を聞いているのかぼんやりしたタイトル（2026年12月21日「カヴァレリッツォの前走の結果とは...」で惹かれないと指摘）
_VAGUE_HOOK = re.compile(r"(結果|素質|魅力|ポイント|状態|評価|真相|実力|可能性|注目点|狙い|特徴)(とは|は)(何|なに)?(…|\.\.\.|？)$")
_REASON_WORDS = re.compile(r"から|ため|ので|おかげ|だけに|ことで|によって")


def _norm(s: str) -> str:
    return re.sub(r"[\s　、。「」『』・,.!?！？…]", "", unicodedata.normalize("NFKC", s))


def headline_terms(headline: str) -> list[str]:
    """見出しの主題を表す語（カタカナ3文字以上・英数字を含む語・【】内の語）"""
    h = unicodedata.normalize("NFKC", headline)
    terms = re.findall(r"[ァ-ヴー]{3,}", h) + re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", h)
    # 漢字の人名（今村聖奈・武豊騎手など）も主題になる。ドレスなど飾りのカタカナ語しか無い見出しで全部落ちたため（12/22）
    terms += [k for k in re.findall(r"[一-龥々]{2,5}(?=騎手|調教師|師|オーナー)", h)]
    terms += [k for k in re.findall(r"[一-龥々]{4}", h) if k not in ("競馬場", "有馬記念")]
    for b in re.findall(r"【([^】]+)】", h):
        terms += [t for t in re.split(r"[・/／\s]", b) if len(t) >= 2]
    return list(dict.fromkeys(terms))


def check_hook_title(title: str, answer: str, script: str, headline: str = "") -> str | None:
    """問題があれば理由を返す（None なら合格）"""
    n = len(title)
    if not (12 <= n <= 42):
        return f"長さ{n}文字"
    if not re.search(r"(？|\?|…|\.\.\.)$", title):
        return "？か…で終わっていない"
    if "人気" in title or "名馬列伝" in title or re.search(r"[【】#＃]", title):
        return "使わない言葉・記号がある"
    if _VAGUE_HOOK.search(title):
        return "何を聞いているのかぼんやりしている"
    if re.search(r"理由|なぜ|どうして", title) and not _REASON_WORDS.search(answer):
        return "理由を問うのに答えの文が理由になっていない"
    a = _norm(answer)
    if len(a) < 8 or a not in _norm(script):
        return "伏せた答えの文が台本に無い"
    # タイトルの固有名詞（カタカナ3文字以上・漢字2文字以上の人名らしき語）が台本にあるか
    s = _norm(script)
    for w in re.findall(r"[ァ-ヴー]{3,}", title):
        if w not in s:
            return f"台本に無い語「{w}」"
    # 見出しと別の話題になっていないか（例: WIN5の記事なのに朝日杯の着順を問うタイトル）
    terms = [t for t in headline_terms(headline) if _norm(t)]
    nt = _norm(title)
    if terms and not any(_norm(t) in nt for t in terms):
        return f"見出しの主題の語が無い（{'・'.join(terms[:5])}）"
    return None


def make_hook_title(pairs: list[tuple[str, str]], script: str, idx: int, headline: str = "") -> str | None:
    for key, model in pairs[:3]:
        try:
            out = call_gemini(key, model, _HOOK_PROMPT + f"記事の見出し: {headline}\n台本:\n" + script)
        except Exception as e:  # noqa: BLE001  タイトルが作れなくても動画は出す
            print(f"[{idx}]  [タイトル] 生成失敗（{model}）: {type(e).__name__}", file=sys.stderr)
            continue
        cands = re.findall(r"タイトル[：:]\s*(.+)\n+\s*答え[：:]\s*(.+)", out)
        if not cands:
            print(f"[{idx}]  [タイトル] 形式違い: {out[:80]}", file=sys.stderr)
            continue
        for t, ans in cands[:3]:
            title = unicodedata.normalize("NFKC", t).strip().strip("「」\"")
            title = title.replace("?", "？")
            bad = check_hook_title(title, ans, script, headline)
            if bad:
                print(f"[{idx}]  [タイトル] 不採用（{bad}）: {title}", file=sys.stderr)
                continue
            print(f"[{idx}]  [タイトル] {title} ／ 動画内の答え: {ans.strip()[:60]}")
            return title
    return None


def add_hook_titles(pairs: list[tuple[str, str]], headlines: list[str] | None = None) -> None:
    headlines = headlines or []
    for p in sorted(Path(OUTPUT_DIR).glob("script_*.txt")):
        idx = p.stem.split("_")[1]
        hl = headlines[int(idx)] if int(idx) < len(headlines) else ""
        title = make_hook_title(pairs, p.read_text(encoding="utf-8"), int(idx), hl)
        if title:
            Path(f"{OUTPUT_DIR}/yt_title_{idx}.txt").write_text(title, encoding="utf-8")


def main() -> None:
    print("=== 脚本生成開始 ===")

    news_items: list[dict] = json.loads(Path(NEWS_JSON).read_text(encoding="utf-8"))
    if not news_items:
        print("ニュースが0件のためスキップします。")
        sys.exit(0)

    api_keys = load_api_keys()
    if not api_keys:
        print("[エラー] GEMINI_API_KEY が1件も設定されていません。", file=sys.stderr)
        sys.exit(1)

    # 最初のキーでモデル一覧を取得（全キー共通のモデルを使用）
    available = list_available_models(api_keys[0])
    candidates = [m for m in PREFERRED_MODELS if m in available]
    if not candidates:
        candidates = available[:3] if available else []
    if not candidates:
        print("[エラー] 利用可能なモデルが見つかりません。", file=sys.stderr)
        sys.exit(1)
    print(f"使用候補モデル: {candidates}")

    # (APIキー, モデル名) の全組み合わせリスト（キー優先でローテーション）
    key_model_pairs = [(key, model) for key in api_keys for model in candidates]
    print(f"試行組み合わせ数: {len(key_model_pairs)} (キー×モデル)")

    Path(OUTPUT_DIR).mkdir(exist_ok=True)

    def generate_one(args):
        i, item = args
        # 書き出しパターンをランダム選択（動画ごとに変化させる）
        opening_pattern = random.choice(_OPENING_PATTERNS)
        print(f"\n--- 記事[{i}] 書き出しパターン: 「{opening_pattern}」 ---")

        summary_text = item.get('summary', '')
        # ウェブナビゲーション的な文言を除去してからGeminiに渡す
        # 例: 「ジュウリョクピエロの全成績と掲示板」「今村聖奈の全成績」など
        summary_text = re.sub(r'[^\n。]*(?:全成績と掲示板|全成績\s|全成績$|\s掲示板)[^\n。]*', '', summary_text)
        # 重複行を除去
        _seen_sum: list[str] = []
        _clean_sum: list[str] = []
        for _sl in summary_text.split('\n'):
            _norm_sl = re.sub(r'\s+', '', _sl).strip()
            if _norm_sl and _norm_sl not in _seen_sum:
                _seen_sum.append(_norm_sl)
                _clean_sum.append(_sl)
        summary_text = '\n'.join(_clean_sum).strip()
        # 関連記事の見出し（別記事の内容）を除去
        summary_text = strip_related_headlines(summary_text)
        print(f"\n--- 記事[{i}]: {item['title'][:60]} ---")
        print(f"[{i}] Gemini入力本文 {len(summary_text)}文字: {summary_text[:120]!r}")

        # タイトルがコメントを名乗っているのに本文に発言が無い記事は作らない。
        # 結果を読み上げるだけの「レース後コメント」動画になってしまうため。
        wants_comments = title_promises_comments(item["title"])
        if wants_comments and not body_has_quote(summary_text):
            print(f"[{i}]  → タイトルはコメントだが本文に発言が無いためスキップ")
            return i, True
        # 「〇〇騎手ら」なのに発言が1人分しか無ければ、タイトルと中身が食い違う
        multi_speakers = wants_comments and title_promises_multiple_speakers(item["title"])
        if multi_speakers and count_quotes(summary_text) < 2:
            print(f"[{i}]  → タイトルは複数人のコメント（〜ら）だが本文の発言が1つ以下のためスキップ")
            return i, True
        sys_prompt = get_system_prompt()
        _BODY_LIMIT = 1500
        if len(summary_text) > _BODY_LIMIT:
            # 文境界（句点または改行）で切り詰めて引用が途中で途切れないようにする
            _cut = summary_text.rfind("。", 0, _BODY_LIMIT)
            if _cut == -1:
                _cut = summary_text.rfind("\n", 0, _BODY_LIMIT)
            body_for_gemini = summary_text[:_cut + 1] if _cut != -1 else summary_text[:_BODY_LIMIT]
        else:
            body_for_gemini = summary_text
        user_content = (
            f"【ニュース】\n"
            f"タイトル: {item['title']}\n"
            f"内容: {body_for_gemini}\n\n"
            f"【書き出し指示】このナレーションは必ず「{opening_pattern}」という一文で始めること。"
        )
        if is_entry_jockey_list(item["title"], summary_text):
            user_content += (
                "\n【この記事について】想定馬と騎手の一覧が主題の記事です。"
                "馬の紹介だけで終わらせず、本文の一覧から「馬名には騎手名」の形で"
                "馬と騎手の組み合わせを5組以上伝えてください。"
                "リード文で紹介されている馬の騎手は必ず含めること。"
                "「騎手未定」の馬に騎手名を作らないこと。"
            )
        if wants_comments:
            user_content += (
                "\n【この記事について】関係者の発言が主題の記事です。"
                "レース結果の羅列で終わらせず、本文の鉤括弧の発言を必ず脚本に入れ、"
                "誰が何を言ったかが伝わるようにしてください。"
                "発言は言い換えず、本文のまま使ってください。"
            )
        if multi_speakers:
            user_content += (
                "タイトルは複数の関係者のコメントを約束しているので、"
                "本文に発言がある関係者を2人以上取り上げ、それぞれ誰の発言かを明示してください。"
                "1人の発言だけで終わらせないこと。"
            )
        promised_count = title_promised_horse_count(item["title"])
        promised_horses: list[str] | None = None  # 抽出前は None
        lenient_sys_prompt = (
            sys_prompt
            + "\n\n【追加指示】元のニュース本文には情報が含まれています。"
            "SKIPは内容が本当にゼロの場合のみ使用してください。"
            "情報が少なくても、記事に書かれていることを最大限活用して必ず脚本を生成してください。"
        )
        skip_count = 0
        for key, model_name in key_model_pairs:
            key_label = f"***{key[-4:]}"
            print(f"[{i}] 使用: key={key_label} model={model_name}")
            current_sys = lenient_sys_prompt if skip_count > 0 else sys_prompt
            try:
                if promised_count and promised_horses is None:
                    try:
                        promised_horses = extract_promised_horses(
                            key, model_name, item["title"], summary_text, promised_count
                        )
                    except QuotaExceeded:
                        raise
                    except Exception as e:
                        print(f"[{i}]  [警告] 推奨馬の抽出に失敗: {type(e).__name__}。次のキー/モデルで再試行します。", file=sys.stderr)
                        continue
                    print(f"[{i}]  タイトルの約束 {promised_count}頭 / 本文の推奨馬: {promised_horses}")
                    if len(promised_horses) < promised_count:
                        print(
                            f"[{i}]  → タイトルは{promised_count}頭を約束しているが本文に"
                            f"{len(promised_horses)}頭しか馬名が無いためスキップ（有料記事の本文欠落など）"
                        )
                        return i, True
                    user_content += (
                        f"\n【この記事について】タイトルで{promised_count}頭の推奨馬を約束している記事です。"
                        f"次の{len(promised_horses)}頭を必ずすべて馬名で挙げ、"
                        "それぞれ本文に書かれている推奨理由・根拠を添えてください："
                        + "、".join(promised_horses)
                        + "。全頭を入れるため、この記事に限り350文字以内まで可とします。"
                    )
                script = call_gemini(key, model_name, user_content, system_prompt=current_sys)
                print(f"[{i}]  [Gemini生出力 {len(script)}文字]: {script!r}")
                # 内容が薄い記事はスキップ（初回は強調プロンプトで再試行）
                if script.strip().upper() == "SKIP":
                    if skip_count == 0:
                        skip_count += 1
                        print(f"[{i}]  → SKIPが返されました。強調プロンプトで再試行します（入力: {len(summary_text)}文字）")
                        continue
                    print(f"[{i}]  → 再試行後もSKIPのためスキップ（動画生成しない）")
                    return i, True
                # 思考型モデル（gemma-4 等）が英語の思考過程を本文に書き出し、
                # その末尾に完成した脚本を付けて返すことがある。そのまま保存すると
                # 英語の思考過程を5分読み上げる動画になる（2026年10月に発生）。
                # 書き出し文の最後の出現位置から後ろだけを脚本として救出し、
                # それでも長すぎる・英字だらけの出力は捨てて次のモデルへ回す。
                script = salvage_final_script(script, opening_pattern)
                bad_reason = invalid_script_reason(script)
                if bad_reason:
                    print(f"[{i}]  → 脚本として不正な出力（{bad_reason}）。次のキー/モデルへ切り替えます。", file=sys.stderr)
                    continue
                # プロンプトリーク検出：システムプロンプトの文言が混入している場合はリトライ
                import re as _re
                PROMPT_LEAK_PATTERNS = [
                    "提供されたニュース本文に書かれていること",
                    "ニュース本文に書かれていない情報は",
                    "推測・補足・創作すべて禁止",
                    "【最重要：絶対に守るルール】",
                    "【スキップ条件",
                    "の指示:",
                ]
                if any(p in script for p in PROMPT_LEAK_PATTERNS):
                    print(f"[{i}]  [警告] プロンプトリーク検出。次のキー/モデルへ切り替えます。", file=sys.stderr)
                    continue
                redirect_pattern = _re.compile(
                    r"[^。]*(?:"
                    r"(?:詳細|詳しく|詳しい情報|最新情報)[^。]*(?:サイト|ウェブ|ページ|公式|こちら|ご確認|ご覧)"
                    r"|(?:この(?:コメント|記事|情報|内容))[^。]*(?:公開|掲載)されています"
                    r"|[^。]*(?:記事|ページ|サイト)[^。]*(?:公開|掲載)されています"
                    r"|[^。]*(?:予想|情報|ニュース)[^。]*について(?:報道|掲載|公開|紹介)されました"
                    r"|[^。]*(?:動画|番組)[^。]*(?:後半|前半|解説|紹介)[^。]*をお届けします"
                    r"|[^。]*(?:解説|情報|視点)をお届けします"
                    r"|[^。]*(?:Yahoo|Google|ヤフー|グーグル)[^。]*(?:ニュース|News)[^。]*(?:提供|配信|掲載|集約)[^。]*(?:されています|されました|しています)"
                    r"|[^。]*(?:ニュース|情報)[^。]*(?:提供元|配信元|ソース)[^。]*(?:から|より)[^。]*(?:提供|配信)[^。]*(?:されています|されました)"
                    r"|[^。]*(?:最新情報|ニュース)[^。]*(?:掲載されました|掲載されています|公開されました|公開されています)"
                    r"|[^。]*(?:No\.1競馬|利用者数\d+万人|netkeiba公式|netkeiba姉妹|netkeiba 姉妹)[^。]*"
                    r"|[^。]*フィルタ(?:ON|OFF)[^。]*"
                    r"|[^。]*コメント非表示[^。]*"
                    r"|[^。]*(?:公式SNS|SNSも展開)[^。]*(?:しています|しました|います)"
                    r")[^。]*。"
                )
                _before_redirect = len(script)
                script = redirect_pattern.sub("", script).strip()
                if len(script) != _before_redirect:
                    print(f"[{i}]  [redirectフィルター] {_before_redirect}文字 → {len(script)}文字")
                # 三点リーダー（…）が含まれている場合は除去して句点前まで切る
                if "…" in script or "..." in script or ".." in script:
                    script = script.replace("...", "").replace("…", "").replace("..", "")
                    script = script.strip()
                    last_period = script.rfind("。")
                    script = script[:last_period + 1] if last_period != -1 else ""
                # フィルター後に内容がなくなった場合はスキップ
                if not script or len(script) < 80:
                    print(f"[{i}]  → フィルター後に内容が不十分（{len(script)}文字）のためスキップ")
                    return i, True
                # 「〇〇が紹介されています」など記事の存在を説明するだけの間接表現を検出
                indirect_pattern = _re.compile(
                    r"(?:コメント|情報|内容|記事|動向|経緯|詳細|見解|意気込み|期待)[^。]*"
                    r"(?:紹介されています|紹介されました|掲載されています|掲載されました|報じられています|報じられました)"
                )
                if indirect_pattern.search(script):
                    print(f"[{i}]  → 間接表現（記事の存在説明）を検出。次のキー/モデルへ切り替えます: {script[:60]}", file=sys.stderr)
                    continue
                # コード・JavaScript が混入している場合はスキップ
                code_leak_pattern = _re.compile(
                    r"window\.[A-Za-z_]\w*\s*[=({]"
                    r"|function\s*\("
                    r"|var\s+\w+\s*="
                    r"|const\s+\w+\s*="
                    r"|let\s+\w+\s*="
                    r"|\{\s*['\"]?\w+['\"]?\s*:"
                    r"|=>|&&|\|\|"
                    r"|document\.|window\.|console\."
                )
                if code_leak_pattern.search(script):
                    print(f"[{i}]  → コード混入を検出。次のキー/モデルへ切り替えます: {script[:60]}", file=sys.stderr)
                    continue
                # 未来レース記事なのにレース結果・展開の創作が含まれている場合はスキップ
                future_race_keywords = _re.compile(
                    r"今日発走|本日発走|発走予定|出走予定|今日の(?:レース|競馬)|今週(?:の)?(?:レース|競馬|注目)|"
                    r"今後|展望|注目馬|出走登録|登録馬|今後の(?:レース|出走)"
                )
                fabricated_result_pattern = _re.compile(
                    r"抜け出した|抜け出し[。、]|逃げ切った|逃げ切り[。、]|差し切った|差し切り[。、]|"
                    r"押し切った|押し切り[。、]|突き抜けた|粘り切った|"
                    r"(?:が|は)制した|(?:が|は)勝利した|(?:が|は)優勝した|(?:が|は)快勝した|"
                    r"(?:が|は)連覇した|(?:が|は)勝ち切った"
                )
                article_text = item.get("title", "") + item.get("body", item.get("summary", ""))
                if future_race_keywords.search(article_text) and fabricated_result_pattern.search(script):
                    # 元記事のsummaryに同じ表現がある場合はステップレース結果の引用であり創作ではない
                    if not fabricated_result_pattern.search(summary_text):
                        print(f"[{i}]  → 未来レース記事にレース結果の創作を検出。次のキー/モデルへ切り替えます: {script[:60]}", file=sys.stderr)
                        continue
                # 馬を抽象的に表現している場合はスキップ
                # 「ある馬」「2着となった馬」「スプリンターたち」「注目激走馬」など、馬名なしの曖昧表現を検出
                # ただし、カタカナ5文字以上の固有名詞（≒競走馬名）がある場合は馬名あり扱いでスキップしない
                abstract_horse_pattern = _re.compile(
                    r"(?:ある馬|その馬|この馬|同馬|該当馬|"
                    r"\d+着(?:と)?なった馬|\d+着の馬|"
                    r"優勝した馬|勝利した馬|連覇した馬|"
                    r"注目激走馬|注目の激走馬|注目馬(?!の[ァ-ン])|"
                    r"スプリンターたち|出走馬たち|各馬(?:が|は|も|に)|強豪馬たち|"
                    r"馬たちが|馬たちは|一堂に会)"
                )
                horse_name_pattern = _re.compile(r'[ァ-ヴー]{5,}')
                if abstract_horse_pattern.search(script) and not horse_name_pattern.search(script):
                    print(f"[{i}]  → 馬名を使わず抽象表現のためスキップ: {script[:60]}")
                    return i, True
                # 馬名後の括弧書き（性別・年齢・所属・厩舎）を除去
                # 例: 「チャリングクロス（牡3、美浦・奥村武厩舎）」→「チャリングクロス」
                # 例: 「メイショウボヌール(牝5＝森沢、父ミッキーアイル)」→「メイショウボヌール」
                # 例: 「スティンガーグラス（牡5歳、栗東・友道康夫厩舎、父キズナ）」→「スティンガーグラス」
                script = _re.sub(r'[（(][牡牝セ騸]\d+歳?[、，,＝=][^）)]*?[）)]', '', script)
                # 騎手・人名後の括弧書き（読み仮名・年齢・所属）を除去
                # 例: 「高橋洸佑(こう、18＝保利平)」→「高橋洸佑」
                script = _re.sub(r'[（(][ぁ-ん]{1,6}[、，,]\d+[＝=][^）)]*?[）)]', '', script)
                # 冒頭の【タイトル】形式を除去（タイトル2重表示防止）
                script = _re.sub(r'^【[^】]{5,}】\s*', '', script).strip()
                # ウェブナビゲーション的な文言を含む文を除去
                # 例: 「スポーツ報知 全成績と掲示板」など
                _nav_pat = _re.compile(
                    r'[^。]*(?:全成績と掲示板|スポーツ報知|スポニチ|日刊スポーツ|競馬ブック)[^。]*。?'
                )
                _before_nav = len(script)
                script = _nav_pat.sub('', script).strip()
                if len(script) != _before_nav:
                    print(f"[{i}]  [ナビ文言除去] {_before_nav}文字 → {len(script)}文字")
                # 重複文を除去（同じ文が2回以上）
                _raw_sents_d = [s.strip() for s in script.split('。') if s.strip()]
                _seen_sents_d: list[str] = []
                _deduped_d: list[str] = []
                for _sd in _raw_sents_d:
                    _norm_sd = _re.sub(r'\s+', '', _sd)
                    if _norm_sd not in _seen_sents_d:
                        _seen_sents_d.append(_norm_sd)
                        _deduped_d.append(_sd + '。')
                _deduped_script = ''.join(_deduped_d).strip()
                if len(_deduped_script) != len(script):
                    print(f"[{i}]  [重複除去] {len(script)}文字 → {len(_deduped_script)}文字")
                script = _deduped_script
                # 空白の重複を整理
                script = _re.sub(r'　+', '　', script).strip()
                # 文の途中で終わっている場合は最後の句点で切る
                if script and not script.endswith("。"):
                    last_period = script.rfind("。")
                    if last_period != -1:
                        script = script[:last_period + 1]
                # タイトルが約束した推奨馬が全頭脚本に入っているか
                if promised_horses:
                    missing = [h for h in promised_horses if h not in script]
                    if missing:
                        print(f"[{i}]  → 推奨馬 {missing} が脚本に無いため次のキー/モデルで再生成します。", file=sys.stderr)
                        continue
                # 「〇〇騎手ら」のタイトルなのに発言が1つしか入っていない脚本は作り直す
                if multi_speakers and len(set(re.findall(r"「[^」]+」", script))) < 2:
                    print(f"[{i}]  → 複数人のコメント記事なのに脚本の発言が1つ以下のため次のキー/モデルで再生成します。", file=sys.stderr)
                    continue
                # ファクトチェック: 元記事にない情報が混入していないか検証
                fc_ok, fc_reason = fact_check_script(
                    key, model_name, item["title"], summary_text, script
                )
                if not fc_ok:
                    print(f"[{i}]  [ファクトチェックNG] {fc_reason[:150]}", file=sys.stderr)
                    print(f"[{i}]  → 元記事にない情報を検出。次のキー/モデルで再生成します。", file=sys.stderr)
                    continue
                print(f"[{i}]  ファクトチェック: {fc_reason[:60]}")

                out_path = Path(f"{OUTPUT_DIR}/script_{i}.txt")
                out_path.write_text(unicodedata.normalize("NFKC", script), encoding="utf-8")
                print(f"[{i}]  → {out_path} 保存 ({len(script)}文字)")
                print(f"[{i}]  プレビュー: {script[:80]}...")
                _check_consecutive_endings(script, i)
                return i, True
            except QuotaExceeded:
                print(f"[{i}]  [key={key_label} / {model_name}] クォータ超過。20秒待機後に次へ切り替えます。", file=sys.stderr)
                time.sleep(20)
            except requests.exceptions.HTTPError as e:
                # ListModels に載っていても generateContent が 404 を返すモデルがある
                # （2026-10 の gemini-2.5-flash-lite）。1モデルの失敗で脚本生成全体を
                # 落とさず、次のキー/モデルへ進む。
                print(f"[{i}]  [key={key_label} / {model_name}] API失敗: {e}。次へ切り替えます。", file=sys.stderr)
        # ここに来る理由はクォータ超過とは限らない。ファクトチェックNGや
        # 語尾チェックで弾かれ続けた場合も全組み合わせを使い切って到達する。
        print(
            f"[{i}] [エラー] 全キー・全モデルを試しましたが、"
            "条件を満たす脚本が得られませんでした。",
            file=sys.stderr,
        )
        return i, False

    with ThreadPoolExecutor(max_workers=len(news_items)) as executor:
        futures = {executor.submit(generate_one, (i, item)): i for i, item in enumerate(news_items)}
        failed = []
        for future in as_completed(futures):
            i, ok = future.result()
            if not ok:
                failed.append(i)

    written = sorted(Path(OUTPUT_DIR).glob("script_*.txt"))

    # ALLOW_PARTIAL_SCRIPTS=1 のときは、一部の記事で脚本生成に失敗しても
    # 成功した分だけで先に進む。1件の失敗のために、生成できていた他の脚本まで
    # 捨ててしまうのを防ぐため。
    # 設定するのは縦型ニュース動画 (keiba_news.yml) のみ。
    # keiba_popular_news / keiba_results は未設定なので、従来どおり
    # 1件でも失敗したら全体を失敗として扱う。
    if failed:
        if os.environ.get("ALLOW_PARTIAL_SCRIPTS") != "1":
            print(f"[エラー] 記事 {failed} のスクリプト生成失敗。", file=sys.stderr)
            sys.exit(1)
        print(
            f"[警告] 記事 {failed} のスクリプト生成に失敗しましたが、"
            f"成功した {len(written)} 件で続行します。",
            file=sys.stderr,
        )

    if not written:
        print("\n生成できた脚本が0件です。動画生成をスキップします。")
        sys.exit(0)

    print(f"\n{len(written)} 件の脚本を生成しました。")
    if os.environ.get("HOOK_TITLE") == "1":
        add_hook_titles(key_model_pairs, [it.get("title", "") for it in news_items])


if __name__ == "__main__":
    main()
