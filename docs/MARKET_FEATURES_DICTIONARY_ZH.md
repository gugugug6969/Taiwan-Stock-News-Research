# 006208 市場特徵欄位字典（中文／English）

本檔是 `research_features_daily` 的閱讀版欄位說明。資料表欄位保留英文 snake_case，另提供中文名稱，方便閱讀與論文討論。

| 群組 | SQLite 欄位 | 中文名稱 | 計算／定義 |
|---|---|---|---|
| 台灣 VIX 市場恐慌 | `vix_close` | 台灣 VIX 收盤值（TAIWAN VIX Close） | 期交所公布的台指選擇權波動率指數收盤值 |
| 台灣 VIX 市場恐慌 | `vix_percentile_252` | VIX 過去 252 交易日歷史百分位（252-day Historical Percentile） | 最近 252 筆 VIX 觀測值中，小於或等於當日值的比例 × 100 |
| 台灣 VIX 市場恐慌 | `vix_change_5d_pct` | VIX 五日變化率（5-day VIX Change %） | 當日 VIX ÷ 五個交易日前 VIX − 1，再 × 100 |
| 006208 技術面 | `etf_rsi_6` | 006208 相對強弱指標六日（RSI 6） | Wilder RSI，6期 |
| 006208 技術面 | `etf_rsi_14` | 006208 相對強弱指標十四日（RSI 14） | Wilder RSI，14期 |
| 006208 技術面 | `etf_bb_percent_b` | 006208 布林通道位置（Bollinger %B） | (收盤價−下軌) ÷ (上軌−下軌)；布林參數 20期、2倍標準差 |
| 006208 技術面 | `etf_bb_bandwidth` | 006208 布林通道寬度（Bollinger Bandwidth） | (上軌−下軌) ÷ 中軌 |
| 006208 籌碼面 | `margin_balance_change_pct` | 融資餘額變化率（Margin Balance Change %） | 當日融資餘額相對前一筆有效資料的百分比變化 |
| 006208 籌碼面 | `short_balance_change_pct` | 融券餘額變化率（Short Balance Change %） | 當日融券餘額相對前一筆有效資料的百分比變化 |
| 006208 籌碼面 | `margin_short_net_change` | 融資增減減融券增減（Margin Change − Short Change） | 融資增減量減融券增減量；保留原始單位，不是淨多空部位 |
| 加權指數大盤環境 | `taiex_return_5d_pct` | 加權指數五日報酬率（TAIEX 5-day Return %） | 當日加權指數 ÷ 五個交易日前指數 − 1，再 × 100 |
| 加權指數大盤環境 | `taiex_return_20d_pct` | 加權指數二十日報酬率（TAIEX 20-day Return %） | 當日加權指數 ÷ 二十個交易日前指數 − 1，再 × 100 |
| 加權指數大盤環境 | `taiex_volatility_20d` | 加權指數二十日波動率（TAIEX 20-day Volatility） | 最近 20 個日報酬率的標準差，單位為百分點 |
| 006208 成交量 | `etf_volume_ratio_5d` | 006208 五日／二十日均量比（5-day / 20-day Average Volume Ratio） | 最近 5 日平均成交量 ÷ 最近 20 日平均成交量 |
| 006208 成交量 | `etf_volume_ratio_20d` | 006208 二十日／六十日均量比（20-day / 60-day Average Volume Ratio） | 最近 20 日平均成交量 ÷ 最近 60 日平均成交量 |
| 006208 成交量 | `etf_volume_change_5d_pct` | 006208 成交量五日變化率（5-day Volume Change %） | 當日成交量相對五個交易日前成交量的百分比變化 |

## 缺值與時間規則

- 原始資料缺漏時保留 NULL，不以前值填補。
- RSI、布林、均量及滾動統計在觀測期數不足時保留 NULL。
- VIX 歷史百分位在累積滿 252 筆資料前保留 NULL。
- 「五日」及「二十日」均指交易日觀測筆數，不是日曆天數。
- 籌碼資料必須保留來源所屬資料日期及實際可取得時間；不可把晚間公布的當日數值假設成當日收盤前已知。
- VIX 目前第三方歷史檔仍標示候選未驗證（candidate_unverified），不可當成已完成官方逐日核對。

## 除權息處理（Corporate Actions & Adjusted Prices）

- 原始收盤價（Raw Close）與還原收盤價（Adjusted Close）分開保存，不覆蓋原始成交資料。
- 006208 的 RSI、布林通道等價格技術指標，必須使用完整的還原收盤價序列計算，避免除息／除權日的機械性價格落差被誤認為真實跌幅。
- 特徵程式遇到還原收盤價缺漏時會停止，不會把還原價與未還原價混在同一序列計算。
- 除權息、分割、反分割及減資事件另存於 `etf_corporate_actions`，保留事件日、除權息前收盤價、參考價、現金股利、股票股利比例及來源。
- 成交量仍保存交易所原始成交股數；若期間有分割或反分割，需另以股數調整因子建立可比較成交量序列，不能直接把原始股數當成同口徑。
- 未完成公司行動事件核對前，不自行用價格跳空推算除權息調整因子。
