# Feature tracker server

The engineer-facing CLI starts and manages the project feature tracker server:

```bash
bash Tools/tools.sh feature-tracker start --project .
bash Tools/tools.sh feature-tracker status --project .
bash Tools/tools.sh feature-tracker list
bash Tools/tools.sh feature-tracker stop --project .
```

`list` shows active project feature servers. `stop` accepts a PID or URL from
`list`, or `--project DIR` to stop that project's managed server. The server
provides document and diagram review within the feature tracker UI.

The lower-level `doc_review.py` commands for standalone document review and
comment handling remain available to skills and the UI by direct path. Existing
`preview-control.sh` calls remain compatible. See
`Documentation/12_DocReview.md` for the review model.
