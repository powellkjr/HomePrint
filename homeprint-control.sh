HOMEPRINT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Source this file in Git Bash from the repository root.
_homeprint_impl() (
    cd "${HOMEPRINT_ROOT:-$(dirname "${BASH_SOURCE[0]}")}" || return 1
    local py="${HOMEPRINT_PYTHON:-python}"
    if [ -z "${HOMEPRINT_PYTHON:-}" ] && [ -x /c/Python313/python.exe ]; then py=/c/Python313/python.exe; fi
    local data_dir="${HOMEPRINT_DATA:-data}"
    case "${1:-status}" in
        start)
            if [ -e "$data_dir/dev.running" ]; then echo "Already running or stale marker"; return 1; fi
            mkdir -p "$data_dir"
            "$py" -m homeprint.dev > "$data_dir/dev.log" 2>&1 &
            local pid=$!
            for ((i=0;i<50;i++)); do
                if [ -f "$data_dir/dev.running" ]; then echo "HomePrint supervisor started. Log: $data_dir/dev.log"; return 0; fi
                if ! kill -0 "$pid" 2>/dev/null; then cat "$data_dir/dev.log"; return 1; fi
                sleep 0.1
            done
            echo "Startup timed out; check $data_dir/dev.log"; return 1 ;;
        stop)
            if [ ! -f "$data_dir/dev.running" ]; then echo "No managed HomePrint server running"; return 0; fi
            touch "$data_dir/dev.stop"
            for ((i=0;i<100;i++)); do
                if [ ! -f "$data_dir/dev.running" ]; then echo "HomePrint stopped"; return 0; fi
                sleep 0.1
            done
            echo "Stop timed out; do not update yet. Check $data_dir/dev.log"; return 1 ;;
        status) if [ -f "$data_dir/dev.running" ]; then "$py" -c 'import os,urllib.request; print(urllib.request.urlopen("http://127.0.0.1:"+os.environ.get("HOMEPRINT_PORT","8088")+"/health",timeout=2).read().decode())'; else echo "HomePrint not running in managed mode"; fi ;;
        version) "$py" -c 'from homeprint.version import VERSION; print(VERSION)' ;;
        export)
            "$py" -m homeprint.release export "${2:-}" ;;
        upgrade)
            local package running=0 rc=0 mode="${2:-}"
            if [ "$mode" = check ]; then
                "$py" -m homeprint.release select "${3:-}"
                return $?
            fi
            package=$("$py" -m homeprint.release select "$mode") || return $?
            [ -n "$package" ] || return 0
            [ -f "$data_dir/dev.running" ] && running=1
            homeprint stop || return
            "$py" "$package" || rc=$?
            source ./homeprint-control.sh
            if [ "$running" = 1 ]; then homeprint start || return 1; fi
            [ "$rc" = 0 ] || return "$rc"
            homeprint version ;;
        deploy) shift; "$py" -m homeprint.pi_deploy "$@" ;;
        logs) tail -n 30 "$data_dir/dev.log" ;;
        *) echo "Usage: homeprint start|stop|status|logs|version|upgrade [check] [package]|export|deploy [archive] [--host USER@HOST]"; return 2 ;;
    esac
)

# Reload in the caller after an upgrade, not just in the subshell.
homeprint() {
    local rc=0
    _homeprint_impl "$@" || rc=$?
    if [ "${1:-}" = upgrade ] && [ "${2:-}" != check ]; then
        source "$HOMEPRINT_ROOT/homeprint-control.sh"
    fi
    return "$rc"
}
