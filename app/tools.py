"""Closed tool schema. Model proposals can only fill an editable input."""

from dataclasses import dataclass
import json
from app.providers.ai import Notice

# Key, command prefix, argument required
COMMANDS = {
    "get_latest_emails": ("latest email", False),
    "search_emails": ("mail search", True),
    "summarize_email": ("summarize email", False),
    "get_unread_emails": ("summarize unread", False),
    "open_whatsapp": ("open whatsapp", False),
    "search_whatsapp_contact": ("search whatsapp", True),
    "read_visible_whatsapp_messages": ("whatsapp summary", True),
    "draft_whatsapp_message": ("draft", True),
    "send_approved_whatsapp_message": ("send whatsapp", True),
    "capture_active_window": ("look at my screen", False),
    "analyze_screen": ("screen image", True),
    "explain_visible_interface": ("screen", True),
    "highlight_screen_element": ("highlight", True),
    "move_cursor": ("move to", True),
    "click_element": ("click", True),
    "scroll_screen": ("scroll", True),
    "type_text": ("type", True),
    "open_allowed_application": ("open", True),
    "cancel_current_action": ("stop", False),
    "save_memory": ("remember", True),
    "retrieve_memory": ("recall", False),
}
SCHEMA = {
    "type": "function",
    "function": {
        "name": "suggest_command",
        "description": "Suggest a command for manual review only when the user wants an action. Never report it as executed. For WhatsApp use the manual draft handoff with recipient: message. No automatic sending.",
        "parameters": {
            "type": "object",
            "properties": {
                "tool": {"type": "string", "enum": list(COMMANDS)},
                "argument": {
                    "type": "string",
                    "description": "Exact label or text. Empty for no arguments.",
                },
            },
            "required": ["tool", "argument"],
            "additionalProperties": False,
        },
    },
}


@dataclass(frozen=True)
class Proposal:
    tool: str
    argument: str

    def command(self):
        if (
            not isinstance(self.tool, str)
            or self.tool not in COMMANDS
            or not isinstance(self.argument, str)
        ):
            raise Notice("Unknown tool or invalid argument.")
        prefix, required = COMMANDS[self.tool]
        if (required and not self.argument.strip()) or (
            not required and self.argument and self.tool != "retrieve_memory"
        ):
            raise Notice("Invalid arguments for this tool.")
        if len(self.argument) > 1000 or not self.argument.isprintable():
            raise Notice("Invalid tool text.")
        if self.tool == "open_allowed_application" and self.argument.lower() not in (
            "paint",
            "calculator",
            "notepad",
        ):
            raise Notice("Application outside allowlist.")
        return (prefix + " " + self.argument).strip()


def decode(name, payload):
    if name != "suggest_command":
        raise Notice("Unexpected model function.")
    args = json.loads(payload) if isinstance(payload, str) else payload
    if not isinstance(args, dict) or set(args) != {"tool", "argument"}:
        raise Notice("Invalid model proposal.")
    return Proposal(**args).command()
