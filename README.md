mailtools
=========

miscellaneous things to filter and manipulate mail

## read-rcgroups.py

Reads rcgroups.com subscription notifications from the Gmail label
`rcgroups` over IMAP and opens each new thread/forum in the browser
(macOS `open`). Processed messages are deleted unless `--no-delete`.

Setup: copy `env.example` to `.envrc` (gitignored), fill in, `direnv allow`.

```sh
./read-rcgroups.py                  # process everything
./read-rcgroups.py -n 5 --no-delete # test on the first 5, keep mail
uv run read-rcgroups.py             # uses the PEP 723 header (Python >= 3.14)
```

Stdlib only; no dependencies.

## rssgen/

See `rssgen/README.md`.
