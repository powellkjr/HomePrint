from html import escape
from pathlib import Path
from .version import VERSION
CSS = Path(__file__).with_name("style.css")
NAV = [("/", "PREVIEW"), ("/quick", "Quick Import"), ("/rules", "Rules"), ("/tickets", "Tickets"), ("/missions", "Missions"), ("/recipients", "Recipients"), ("/equipment", "Equipment"), ("/locations", "Locations"), ("/icons", "Icons"), ("/overrides", "Overrides"), ("/calendars", "Calendars"), ("/schedules", "Schedules"), ("/history", "History"), ("/settings", "Settings")]
def page(body, path):
    active = {"/import-save":"/quick", "/ticket-edit":"/tickets", "/ticket-print":"/tickets", "/ticket-confirm":"/tickets","/generate":"/", "/import":"/quick", "/config":"/rules", "/rule":"/rules"}.get(path,path)
    nav = "".join(f'<a class="{"active" if url == active else ""}" href="{url}">{name}</a>' for url,name in NAV)
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>HomePrint</title><style>{CSS.read_text(encoding="utf-8")}</style></head><body><header>HomePrint <small>v{VERSION}</small></header><div class="layout"><nav>{nav}</nav><main>{body}</main></div><script src="/manage.js"></script><footer>HomePrint v{VERSION} | Local development | Preview only</footer></body></html>'
