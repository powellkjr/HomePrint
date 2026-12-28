#!/bin/bash
# Installed at /usr/local/bin/homeprint on the Pi.
set -euo pipefail
case "${1:-status}" in
    start|stop|restart) exec sudo systemctl "$1" homeprint.service ;;
    status)
        systemctl status homeprint.service --no-pager
        exec /opt/homeprint/venv/bin/python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8088/health",timeout=5).read().decode())'
        ;;
    version) cd /opt/homeprint/app; exec /opt/homeprint/venv/bin/python -c 'from homeprint.version import VERSION; print(VERSION)' ;;
    logs) exec sudo journalctl -u homeprint.service -n 60 --no-pager ;;
    check) cd /opt/homeprint/app; exec /opt/homeprint/venv/bin/python -m homeprint.pi_install health ;;
    uninstall) exec sudo /usr/bin/python3 -I /opt/homeprint/app/homeprint/pi_install.py uninstall ;;
    *) echo "Usage: homeprint start|stop|restart|status|version|logs|check|uninstall"; exit 2 ;;
esac
