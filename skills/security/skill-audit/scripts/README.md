# scan.sh: deterministyczny pre-skan dla skill-audit

```bash
bash scan.sh /ścieżka/do/skilla             # 0 = czysto, 1 = REVIEW, 2 = BLOCK, 3 = skan nie działa (traktuj jak BLOCK)
bash scan.sh -a allow.tsv /ścieżka/do/skilla
```

- Wynik skanu to **minimalny werdykt**: model w kroku 4–5 może go podnieść, nigdy obniżyć.
- Wypisuje tylko dopasowany fragment (`grep -o`), a znaki niewidoczne jako kody `U+…`, żeby do czytającego trafiało jak najmniej tekstu atakującego.
- `allow.tsv` (poza skanowanym repo): `kategoria<TAB>ścieżka/względna<TAB>sha256`. Każda zmiana pliku unieważnia wyjątek.
  Hasha liczysz: `sha256sum ścieżka`. Nie da się wyłączyć: symlink-outside, invisible-encoding, binary-or-unreadable, unicode-tags-bidi, homoglyph.
- macOS: `brew install grep coreutils`.

## GitLab CI (repo skilli)

Skaner musi pochodzić spoza PR-a, inaczej PR po prostu go zmieni.

```yaml
skill-scan:
  image: debian:stable-slim
  before_script:
    - apt-get update -qq && apt-get install -y -qq git file >/dev/null
    - git clone --depth 1 https://gitlab.com/<ty>/skill-scanner.git /scanner   # osobne repo albo branch bazowy
  script:
    - |
      max=0
      for d in skills/*/; do
        r=0; bash /scanner/scan.sh -a /scanner/allow.tsv "$d" || r=$?
        [ "$r" -gt "$max" ] && max=$r
      done
      [ "$max" -ge 2 ] && exit 2
      exit "$max"
  allow_failure:
    exit_codes: [1]   # REVIEW = żółte, BLOCK/3 = czerwone
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
```
