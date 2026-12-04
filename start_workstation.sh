#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
pg_bins=(/usr/lib/postgresql/*/bin)
export PATH="${pg_bins[0]}:$PATH"
export PORTAL_MODEL="${PORTAL_MODEL:-qwen2.5:7b}" OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_CONTEXT_LENGTH="${OLLAMA_CONTEXT_LENGTH:-4096}" OLLAMA_NUM_PARALLEL=1
# Ollama 0.12.6: a comma creates an empty remote-host allowlist.
if [[ "${PORTAL_ALLOW_EXTERNAL_AI:-0}" != 1 ]]; then export OLLAMA_REMOTES=,; fi
install -d -m 700 -o postgres -g postgres /data/postgres
install -d -m 700 -o portal -g portal /data/{media,ollama,huggingface,vector_stores,config,progress}
install -d -m 700 -o redis -g redis /data/redis
install -d -m 775 -o postgres -g postgres /var/run/postgresql
export DJANGO_SECRET_KEY="$(runuser -u portal -- python -c "from pathlib import Path; from start_demo import local_secret; print(local_secret(Path('/data/config/secret.key')))")"
pg() { runuser -u postgres -- "$@"; }
as_portal() { runuser -u portal -- "$@"; }
# initdb ve pg_ctl kullanıcı hesabıyla çalışır. Veritabanı yalnız Unix soketini dinler.
if [[ ! -s /data/postgres/PG_VERSION ]]; then
    pg initdb -D /data/postgres --auth-local=peer --auth-host=scram-sha-256 --encoding=UTF8
fi
pids=()
stop_services() {
    trap - EXIT TERM INT
    if (( ${#pids[@]} )); then kill -TERM "${pids[@]}" 2>/dev/null || true; fi
    pg pg_ctl -D /data/postgres -m fast -w stop >/dev/null 2>&1 || true
    wait || true
}
trap stop_services EXIT
trap 'exit 0' TERM INT
pg pg_ctl -D /data/postgres -o "-c listen_addresses='' -k /var/run/postgresql" -l /data/postgres/server.log -w start
if [[ "$(pg psql -Atqc "SELECT count(*) FROM pg_roles WHERE rolname='portal'")" = 0 ]]; then pg createuser portal; fi
if [[ "$(pg psql -Atqc "SELECT count(*) FROM pg_database WHERE datname='portal'")" = 0 ]]; then pg createdb -O portal portal; fi
runuser -u redis -- redis-server --bind 127.0.0.1 --dir /data/redis --appendonly yes &
pids+=($!)
runuser -u portal -- ollama serve &
pids+=($!)
for attempt in {1..60}; do if ollama list >/dev/null 2>&1; then break; fi; sleep 1; done
if [[ -n "${PORTAL_GGUF:-}" ]] && ! ollama show "$PORTAL_MODEL" >/dev/null 2>&1; then
    [[ -r "$PORTAL_GGUF" ]] || { echo "GGUF dosyası okunamadı: $PORTAL_GGUF" >&2; exit 1; }
    printf 'FROM %s\n' "$PORTAL_GGUF" > /tmp/portal.Modelfile
    ollama create "$PORTAL_MODEL" -f /tmp/portal.Modelfile
fi
if ! ollama show "$PORTAL_MODEL" >/dev/null 2>&1; then ollama pull "$PORTAL_MODEL"; fi
as_portal python manage.py migrate --noinput
runuser -u portal -- python embedding_server.py &
embedding_pid=$!
pids+=($embedding_pid)
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/health', timeout=2)" 2>/dev/null; do
    kill -0 "$embedding_pid" || { echo "MiniLM başlatılamadı." >&2; exit 1; }
    sleep 2
done
as_portal python prepare_workstation.py
runuser -u portal -- celery -A ai_portal worker --loglevel=INFO --concurrency=1 --pool=solo &
worker_pid=$!
pids+=($worker_pid)
until as_portal celery -A ai_portal inspect ping --timeout=3 >/dev/null 2>&1; do
    kill -0 "$worker_pid" || { echo "Celery başlatılamadı." >&2; exit 1; }
    sleep 1
done
runuser -u portal -- daphne -b 0.0.0.0 -p 2026 ai_portal.asgi:application &
pids+=($!)
wait -n "${pids[@]}"
exit 1
