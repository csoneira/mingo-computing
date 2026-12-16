# P069 acceptance / P070 branch and runtime routes

2026-12-16T14:29:12+02:00; ChatGPT; parent ad52275ad5501c4dd2db3ad97fc6f19fbffa6114.

P069 verified installed UI 7da7d43af263b55465d88607186d0440d91830b2, worker unchanged 29c711da0832efc458a75e4deb9b8c4e0884322e, served hash 48554f349d5a5c3162f075e607957ceb2f03615c0592b04681fbf3e7978629b8, installation UTC 2026-12-16T12:27:45.373229Z, snapshot age 43.6s, ten execution rows/seven products, only station0 observed. Guards PASS; elapsed 0.695s. HTML-only rollback backup retained; no cron/worker/server/reconstruction changes.

User suspects branch/directory configuration. Actual source inspection confirms separate path mechanisms: Python path_config supports repo_root override; shell dataflow.sh derives its own checkout and .venv; cron root substituted at setup; explicit external canonical profile selects station roots; dashboard fixed station base and configurable simulation inputs. Do not redirect main globally to develop, which would mix code, config, writer state and scientific outputs. Document proposed explicit role alignment; P070 measures actual routes and broader bounded scheduler/gate evidence before exact config correction. No installed config or activation change. User has not authorized scientific production activation.
