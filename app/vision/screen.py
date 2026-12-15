"""Read-only window explanation and standard control guidance."""

from app.providers.ai import Notice


def describe(target, items):
    from app.automation.windows import LABELS

    x, y, right, bottom = target.rect
    lines = []
    for e in items:
        if e.name not in LABELS:
            continue
        cx, cy = e.center
        if not x <= cx < right or not y <= cy < bottom:
            continue
        column = ("left", "center", "right")[3 * (cx - x) // (right - x)]
        row = ("top", "middle", "bottom")[3 * (cy - y) // (bottom - y)]
        lines.append(f"{e.kind} · {e.name} · {row} {column}")
    return "\n".join(lines)[:5000]


def guide(text, cfg, stop, gate, emit, status, analyze):
    from app.automation.windows import select, inspect, find

    t = select(gate, stop, status)
    items = inspect(t, stop)
    labels = describe(t, items)
    cmd = text.lower()
    if cmd.startswith("highlight "):
        el = find(items, text[10:].strip())
        cfg["post"]("highlight", (t, el.rect))
        return "Highlight requested for " + el.name
    if not labels:
        raise Notice("No supported controls found. Try Notepad or switch to the main app window.")
    if cmd == "inspect" or cfg["provider"] == "Offline":
        return labels
    return analyze(
        "Screen guidance from a list of standard controls only. Name one visible control and its location, then explain the next step. No document or page text is available. Ask when uncertain. "
        + text,
        t.title + "\n" + labels,
        cfg,
        stop,
        gate,
        emit,
    )


def explain(target, text, cfg, stop, gate, emit, status, analyze):
    from app import agent_mode, live
    from app.automation.windows import SCREEN_APPS, bounded, window_target
    from app.privacy import protect

    def verify():
        if stop.is_set() or window_target(target.hwnd) != target:
            raise Notice("The selected window changed. Switch to it and try again.")

    verify()
    if target.title not in SCREEN_APPS:
        raise Notice(
            "Switch to Brave, VS Code, Notepad, Paint, Calculator or File Explorer, then open Ronnie again."
        )
    gate.check(
        "Screen",
        f"Explain {target.title} (PID {target.pid})? Read its title, visible labels and text locally. No screenshot or input values.",
        stop,
        always_ask=True,
    )
    verify()
    status("Working")
    try:
        title, items = bounded(agent_mode.read_screen, 70, 3.0, target.hwnd, timeout=5)
    except TimeoutError:
        raise Notice("That window did not respond. Bring it forward and try again.") from None
    verify()
    if live.private_page(title, [name for _, name, _ in items]):
        raise Notice("This window looks private. Switch to a different page.")
    data = agent_mode.describe(title, items)
    protect(data)
    if not items:
        raise Notice("No readable controls or text in this window. Try another tab or app.")
    if cfg["provider"] == "Offline":
        return f"{title}\nVisible items:\n" + "\n".join(
            f"• {kind}: {name}" for kind, name, _ in items[:15]
        )
    return analyze(
        "Screen explanation. Summarize the active window and its visible content, then suggest one useful next step. Use only the supplied title and accessible labels. No pixels are available. "
        + text,
        data,
        cfg,
        stop,
        gate,
        emit,
    )
