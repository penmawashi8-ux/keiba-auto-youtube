# 東京大賞典 2026（第72回・12月29日・大井 ダート2000m外回り）

- `horses.json` … 出走予定16頭の全成績（地方競馬情報サイト。JRA・海外の分も含む。12/25朝時点）。作り方: `scripts/nar_horses.py`
- `card.json` … 確定した枠順（12/25発表、9レース・15:40発走）。作り方: `scripts/nar_card.py`
- `past10.json` … 2016〜2025年の東京大賞典の全着順（枠・人気・タイム・上がり・通過順・Rt以外）。作り方: `scripts/nar_results.py`
- `prep2026.json` … 2026年の前哨戦など12レースの結果

## 取り先
- 特設ページ（出走馬・見どころ・データ分析）: https://www.keiba.go.jp/dirtgraderace/2026/1229_tokyodaishoten/racecard.html （枠順は12/25に発表）
- 出馬表は `TodayRaceInfo/DebaTable?k_raceNo=9&k_raceDate=2026%2f12%2f29&k_babaCode=20`（12/25 11時に枠順あり。特設ページより先に出る）
- tokyocitykeiba.com は403で取れない。netkeiba も403
- `web_fetch.yml` の保存名は90文字で切れる。RaceMarkTable は `k_raceNo` → `k_raceDate` → `k_babaCode` の順に書く（逆だと上書きされる）

## 注意
- 当日は事前抽選の入場券か指定席券を持つ人だけ入場できる（特設ページより）
- 国際GI。12/21にナルカミなども選定馬にいたが、12/24の最終発表の16頭には入っていない
- 12/25の出馬表は15頭。24日の最終発表にいたナイトオブファイアは入っていない（理由は未確認）。horses.json には残っている
