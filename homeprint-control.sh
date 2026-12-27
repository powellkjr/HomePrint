# Source this file in Git Bash from the repository root.
homeprint() {
    local data_dir="${HOMEPRINT_DATA:-data}"
    case "${1:-status}" in
        start)
            if [ -e "$data_dir/dev.running" ]; then echo "Already running or stale marker"; return 1; fi
            mkdir -p "$data_dir"
            python -m homeprint.dev > "$data_dir/dev.log" 2>&1 &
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
        status) if [ -f "$data_dir/dev.running" ]; then python -c 'import os,urllib.request; print(urllib.request.urlopen("http://127.0.0.1:"+os.environ.get("HOMEPRINT_PORT","8088")+"/health",timeout=2).read().decode())'; else echo "HomePrint not running in managed mode"; fi ;;
        logs) tail -n 30 "$data_dir/dev.log" ;;
        *) echo "Usage: homeprint start|stop|status|logs"; return 2 ;;
    esac
}
