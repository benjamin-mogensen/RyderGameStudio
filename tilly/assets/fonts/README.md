# Fonts

Both families are self-hosted so the Tilly pages load with no third-party requests.

| File | Family | Source | Licence |
| --- | --- | --- | --- |
| `Nunito-Variable.woff2` | Nunito, variable weight 200–1000 | `../children-books/01-dentist/fonts/Nunito-Variable.ttf` | SIL Open Font License 1.1, see `OFL.txt` |
| `Fraunces-Variable.woff2` | Fraunces, variable axes `wght`, `opsz`, `SOFT`, `WONK` | [google/fonts `ofl/fraunces`](https://github.com/google/fonts/tree/main/ofl/fraunces), file `Fraunces[SOFT,WONK,opsz,wght].ttf` | SIL Open Font License 1.1, see `OFL-Fraunces.txt` |

Both files are subset to Latin and Vietnamese glyphs and written as WOFF2. Chinese and Japanese text falls back to the reader's system CJK fonts (set in `--font-display` and `--font-body` in `assets/css/site.css`), so the page does not carry multi-megabyte CJK webfonts.

`tilly/tools/update_from_source.py` regenerates `Nunito-Variable.woff2` when `fontTools` and `brotli` are installed. `Fraunces-Variable.woff2` was converted once from the source above with the same subset rules; replace it from that source if the Google Fonts release changes.
