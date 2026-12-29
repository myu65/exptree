# ケースの根拠文献

| # | 文献 | 使った事実 |
|---|---|---|
| 1 | Box, G. E. P. (1991). Teaching Engineers Experimental Design with a Paper Helicopter. (williamghunter.net 掲載, © George E. P. Box) https://williamghunter.net/george-box-articles/teaching-engineers-experimental-design-with-a-paper-helicopter | 8 因子・16 ラン（1/16 部分実施要因計画）の教材。Fig.2 に因子・水準・主効果（P 0.13, W 0.77, L −0.40, B 0.02, C 0.05, F −0.10, T −0.15, M 0.17）と 16 ランの滞空時間。結論は Wing Length と Body Length が重要、最良の隅は長い翼・短い胴で 3.3 s。 |
| 2 | Box, G. E. P., Hunter, W. G., Hunter, J. S. (1978). Statistics for Experimenters. Wiley. | 部分実施要因計画・主効果・正規プロット（Daniel's normal plot）の教科書的な説明。 |
| 3 | Bisgaard, S. (1988). A Practical Aid for Experimenters. Starlight Press. | 8/16 ラン計画の表と性質（解像度 IV、3 因子までの完全実施要因を 2 回繰り返しで含む）。 |
| 4 | Fisher, R. A. (1935). The Design of Experiments. | ランダム化・ブロックの原典（教材内で言及）。 |

## データについて

`data/helicopter_16runs.csv` は Fig.2 の 16 ランを転記し、列 C/F/T/M は解像度 IV の生成関係
（C=P·W·L, F=W·L·B, T=P·L·B, M=P·W·B）で再構成した。再構成後の主効果は文献値と一致する
（P 0.125 vs 0.13, W 0.775 vs 0.77, L −0.400, B 0.025 vs 0.02, C 0.050, F −0.100, T −0.150, M 0.175 vs 0.17）。
